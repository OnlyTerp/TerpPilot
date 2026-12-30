"""Requests the way they come out of a microphone, said to the whole session: which of them make it do the wrong thing?

    python lab/realspeech_test.py                       every set in lab/realspeech, and nothing worse than its known.json
    python lab/realspeech_test.py talk stops            only these sets
    python lab/realspeech_test.py show [set ...]        also every wrong one, with what was done instead
    python lab/realspeech_test.py part 1/4              a quarter of the rows, for whoever runs them side by side
    python lab/realspeech_test.py try "close the tab" ["no, the other one" ...]        what becomes of these words, one after the other
    python lab/realspeech_test.py keep                  writes known.json: the ones that are still wrong
    python lab/realspeech_test.py file ROWS.jsonl       only the rows of this file, which may lie anywhere
    python lab/realspeech_test.py out RESULTS.json      also writes down what became of every row, for lab/realspeech/versus.py
    python lab/elsewhere.py lab/realspeech_test.py ...  the same where there is no Windows
    REALSPEECH_TREE=/path/to/another/checkout           the same rows for the version that lies there

No microphone, model, window or account. said_test.py's session runs, with its stand-ins for hands, screen and planner, and the words come in where this PC's own ears
hand them over (Session.turn_here). A short wait of the program is not waited for: when it says "I look again in two seconds", that look comes at once.

A row of lab/realspeech/*.jsonl:
    say      the words, or a list of what he says one after the other. The next one comes when the last is done, or "+..." after a breath, before anybody took the first part for all of it,
             or "~..." a moment too late for that: the first part is on its way. What can be taken back is done by then, and the rest still waits
    may      what may be done without asking anybody: patterns for the deeds as deeds() writes them, one for each deed in order. [] is nothing at all. Default []
    or       other lists that are fine as well
    must     true: it has to be done at once, a model is not good enough (a stop, mostly)
    model    false: the model must not get it either (talk that is nothing for it, after a stop). Default true
    keeps    words that the model has to be told when it gets the request
    at       the page in front (PAGES of said_test.py) and "with": the moment, one of MOMENTS below
    job      a request that the model is still at work on when he says it. A stop then shows as "stop", and a question whether to stop as "held"
    kind     what goes wrong when it goes wrong: one short name
    why      for the reader, when the words alone do not say it

What comes of a row:
    right    done at once, and what he meant
    model    nothing was done yet, and the model was told his words. No proof that it goes well, but nothing went wrong so far
    WRONG    something was done that he did not ask for, or a stop did not stop
    lost     nothing was done and nobody was told of words that wanted something ("must", or neither deed nor model)
"""
import collections
import json
import os
import re
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
TREE = Path(os.environ.get("REALSPEECH_TREE") or HERE.parent).resolve()          # which version of TerpPilot hears them: another one can take the same rows
SETS, KNOWN = HERE / "realspeech", HERE / "realspeech" / "known.json"
WORDS = sys.argv[1:]
sys.argv[1:] = []
RIGHT, MODEL, WRONG, LOST = "right", "model", "WRONG", "lost"
GOAL = re.compile(r'(?:Goal|goal is really|his words|He said): ("(?:[^"\\]|\\.)*")')


def folders():
    """A PC without Windows has no list of his folders, and the part for files does not start without one."""
    if os.name == "nt":
        return
    import winreg
    home = Path(os.environ["ELSEWHERE_HOME"])
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
        for name, folder in (("Desktop", "Desktop"), ("Personal", "Documents"), ("{374DE290-123F-4565-9164-39C4925E467B}", "Downloads"), ("My Pictures", "Pictures"), ("My Music", "Music"), ("My Video", "Videos")):
            (home / folder).mkdir(exist_ok=True)
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, str(home / folder))


def rows(names=(), file=None):
    """(set, row) for all that is written down, or only for what is in this file."""
    for path in [Path(file)] if file else sorted(SETS.glob("*.jsonl")):
        if names and path.stem not in names:
            continue
        for n, line in enumerate(path.read_text("utf-8").splitlines(), 1):
            if line.strip():
                try:
                    yield path.stem, json.loads(line)
                except ValueError as e:
                    raise SystemExit(f"{path.name}:{n}: {e}")
    if not file and (not names or "frames" in names):
        sys.path.insert(0, str(SETS))
        import frames
        for row in frames.rows():
            yield "frames", row


def turns(row):
    return [row["say"]] if isinstance(row["say"], str) else row["say"]


def verdict(row, did, told, stopped=False):
    """What came of it. did: the deeds, in order. told: what the model was asked."""
    ways = [row.get("may", []), *row.get("or", [])]
    fits = lambda way: len(way) == len(did) and all(re.search(p, d, re.I) for p, d in zip(way, did))
    begun = lambda way: len(did) < len(way) and all(re.search(p, d, re.I) for p, d in zip(way, did))
    if did and not (any(map(fits, ways)) or told and not row.get("must") and any(map(begun, ways))):
        return WRONG
    if told and row.get("model", True) is False:
        return WRONG
    if row.get("must"):
        return RIGHT if did else LOST
    if did and not told:
        return RIGHT
    if told:
        low = " ".join(told).casefold()
        return MODEL if all(x.casefold() in low for x in row.get("keeps", ())) else LOST
    return RIGHT if [] in ways else LOST


class World:
    """One session for all rows. Each begins as if nothing had been said yet."""

    def __init__(self):
        folders()
        sys.path[:0] = [str(TREE / "lab"), str(TREE / "src")]
        os.chdir(TREE)
        import said_test as said
        import everyday_test
        import meetings
        meetings.Meetings.ears = staticmethod(lambda: [])  # which programs have the microphone
        said.Page.doc = None                            # what a real page is read through
        self.said, self.named = said, everyday_test.named
        self.s = s = said.world(follow=True)
        self.waits, self.timer = [], []
        find = said.reflex.find

        def found(*a, **k):
            if (r := find(*a, **k)) and r.kind == "timer":
                self.timer[:] = [r.value]
            return r
        said.reflex.find = found
        s.alone = True                                  # this PC's own ears and voice, no voice service
        s.think_ahead = lambda: False                   # what the model reads while he may still go on is no request yet, and would only look like one here
        rest, app = said.app.rest_of, said.app
        self.waiting = False
        app.rest_of = lambda goal: rest(goal) if self.waiting else 0.0         # how long what cannot be taken back waits for more of his words. Only rows with "~" say more
        quiet = s.quiet_left
        s.quiet_left = lambda *a, **k: quiet(*a, **k) if self.waiting else 0.0
        self.gate, self.asked = threading.Event(), threading.Event()
        self.gate.set()
        ask = said.Brain.ask

        def slowly(brain, *a, **k):
            self.asked.set()
            self.gate.wait(20)
            return ask(brain, *a, **k)
        said.Brain.ask = slowly
        s.ears.level = s.ears.peak = .08
        s.later = self.waits.append
        s.voice.hush, s.voice.go_on = lambda: False, lambda: None
        s.speak = lambda text, **k: said.soak.seen.append(dict(t="note", text=text))
        s.played = lambda *a, **k: False                # nothing plays, so nothing of it can be the PC's own sound

    def deeds(self):
        """Each thing that was done, in words: "timer set 600 pasta", "sys app Discord mute", "pc pause"."""
        said, left, out = self.said, list(self.said.STEP), []
        for d in said.DID:
            x = next((x for x in left if (x.get("do") if isinstance(x, dict) else said.SPLIT.get(x[0], x[0])) == d), None)
            if x is not None:
                left.remove(x)
            if isinstance(x, dict):
                more = " ".join(json.dumps(v, ensure_ascii=False, default=str) if isinstance(v, (dict, list)) else str(v) for k, v in x.items() if k != "do" and v not in (None, "", False))
            else:
                more = str(x[1] or "") if x else ""
            if d == "timer" and self.timer:
                more += " " + json.dumps(self.timer[0], default=str, ensure_ascii=False)
            out.append(re.sub(r"\b1\d{12}\b", "#", f"{d} {more}".strip()))         # a timer is called after the moment it was set
        return out

    def idle(self):
        s = self.s
        return s.jobs.empty() and (not s.active or s.active is self.running) and not s.piece[0] and not s.head and s.ran.is_set()

    def over(self):
        """Nobody says anything more, so that was all of it."""
        while self.s.piece[0] and self.waits:
            self.waits.clear()
            self.s.turn_over(*self.s.piece, self.s.epoch)

    def settle(self, most=8):
        """Until nobody works on it any more."""
        end = time.time() + most
        while time.time() < end:
            self.over()
            if self.idle():
                time.sleep(.003)
                if self.idle():
                    return
            time.sleep(.001)
        raise AssertionError("it never came to an end")

    def clear(self):
        said = self.said
        for x in (said.DID, said.STEP, said.HEARD, said.ASKED, said.soak.seen, self.timer, self.waits):
            x.clear()

    def fresh(self, row):
        """As if nothing had been said yet, and then what this row needs."""
        s, pilot = self.s, self.s.terppilot
        doubt, s._stop_doubt = getattr(s, "_stop_doubt", None), None
        if doubt:
            pilot.release(doubt["owner"])
        s.forget()
        s.state, s.outcome, s.answered, s.address_maybe, s.near = "live", None, 0.0, None, .08
        pilot.halted = False
        self.said.before(s, row.get("at", "social"), MOMENTS[row["with"]](self.said) if row.get("with") else None)
        s.host.hello.level = lambda: 99                 # he is not new here, so nothing is taught
        self.running = s.active                         # a long job that a moment put there runs on by itself
        if row.get("job"):
            self.asked.clear()
            self.gate.clear()
            self.hear(row["job"])
            self.over()
            if not self.asked.wait(8):
                raise AssertionError(f"{row['job']!r} is no job for the model")
        self.clear()

    def hear(self, text):
        now = time.perf_counter()
        self.s.turn_here(text, now - .4, now - .05)

    def say(self, row):
        """(deeds, what the model was asked, what he saw) after the last of his words. Of the ones before it only what they left behind counts, unless they are still being said."""
        said, s = self.said, self.s
        self.fresh(row)
        words = turns(row)
        for n, text in enumerate(words):
            if text.startswith("~"):
                self.over()
                time.sleep(.05)
            elif n and not text.startswith("+"):
                self.settle()
                self.clear()
            self.waiting = n + 1 < len(words) and words[n + 1].startswith("~")
            self.hear(text.lstrip("+~"))
        held = False
        if row.get("job"):
            self.over()
            time.sleep(.02)
            held = not s.terppilot.clear.is_set()
            if held and (doubt := s._stop_doubt):       # nobody answers "Stop it?" here
                s._stop_doubt = None
                s.terppilot.release(doubt["owner"])
            if "stop" in said.DID:                      # the stand-in for Session.stop only writes it down
                s.terppilot.halted = True
            self.gate.set()
        self.settle()
        told = [json.loads(m[-1]) for h in said.HEARD if (m := GOAL.findall(h))]
        return ["held"] * held + self.deeds(), told, [m.get("text") or m.get("why") or "" for m in said.soak.seen if m["t"] in ("note", "result")]


MOMENTS = dict(
    timer=lambda said: lambda s: said.timer(s, "the pasta"),
    timers=lambda said: lambda s: [said.timer(s, "the pasta"), said.timer(s, "the laundry", at=time.time() + 1800)],
    running=lambda said: said.running,
    ringing=lambda said: said.ringing,
    drawing=lambda said: said.drawing,
    found=lambda said: lambda s: said.found(s, "invoice.pdf"),
    deeds=lambda said: said.deeds,
    rolling=lambda said: said.rolling,
    quiet=lambda said: said.quiet,
    held=lambda said: said.held,
    routine=lambda said: said.shows,
)


def itself():
    """Does the judge know right from wrong?"""
    return all(verdict(row, did, told) == how for row, did, told, how in (
        (dict(may=["^pc pause"]), ["pc pause"], [], RIGHT), (dict(may=["^pc pause"]), ["pc play"], [], WRONG), (dict(may=["^pc pause"]), [], ["pause it"], MODEL), (dict(may=["^pc pause"]), [], [], LOST),
        (dict(may=["^open", "^pc"]), ["open discord"], [], WRONG), (dict(may=["^open", "^pc"]), ["open discord"], ["and pause"], MODEL), (dict(may=["^open", "^pc"]), ["open discord", "pc pause"], [], RIGHT),
        (dict(), ["pc pause"], [], WRONG), (dict(), [], ["talk"], MODEL), (dict(), [], [], RIGHT), (dict(model=False), [], ["talk"], WRONG),
        (dict(may=["^stop"], must=True), [], ["stop"], LOST), (dict(may=["^stop"], must=True), ["stop"], [], RIGHT), (dict(may=["x"], keeps=["milk"]), [], ["add mill"], LOST)))


def main():
    show, keep = "show" in WORDS, "keep" in WORDS
    part, file, out = (WORDS[WORDS.index(x) + 1] if x in WORDS else None for x in ("part", "file", "out"))
    into = out and Path(out).resolve()              # World goes to the folder of the version it runs
    if "try" in WORDS:
        w = World()
        came = w.say(dict(say=WORDS[WORDS.index("try") + 1:]))
        print(*(f"{a:6}{b}" for a, b in zip(("did", "model", "saw"), came)), sep="\n")
        return 0
    names = [x for x in WORDS if x not in ("show", "keep", "part", part, "file", file, "out", out)]
    print("PASS" if (fine := itself()) else "FAIL", "the judge knows right from wrong")
    todo = list(rows(names, file))
    if part:
        n, of = map(int, part.split("/"))
        todo = todo[n - 1::of]
    w, table, bad, every, began = World(), collections.defaultdict(collections.Counter), [], [], time.time()
    for name, row in todo:
        did, told, saw = w.say(row)
        how = verdict(row, did, told)
        table[name][how] += 1
        every.append(dict(set=name, say=turns(row), kind=row.get("kind", ""), how=how, did=did, told=told))
        if how in (WRONG, LOST):
            bad.append((name, " / ".join(turns(row)), row.get("kind", ""), how, did, told, saw))
    print(f"\n{'':16}{'right':>8}{'model':>8}{'WRONG':>8}{'lost':>8}      of")
    total = sum(table.values(), collections.Counter())
    for name, c in [*sorted(table.items()), ("all", total)]:
        print(f"{name:16}{c[RIGHT]:8}{c[MODEL]:8}{c[WRONG]:8}{c[LOST]:8}{sum(c.values()):8}")
    print(f"\n{time.time() - began:.0f} s")
    if into:
        into.write_text(json.dumps(every, ensure_ascii=False), "utf-8")
    if show:
        for name, text, kind, how, did, told, saw in sorted(bad, key=lambda x: (x[0], x[2], x[3])):
            print(f"{how:6}{name}/{kind}   {text}\n          did {did}  model {[t[:90] for t in told]}  saw {[x[:70] for x in saw][-2:]}")
    if keep:
        KNOWN.write_text(json.dumps(sorted(f"{n}: {t}" for n, t, *_ in bad), indent=1, ensure_ascii=False) + "\n", "utf-8")
        print("written down")
        return 0
    known = set(json.loads(KNOWN.read_text("utf-8"))) if KNOWN.is_file() else set()
    new = [f"{h} {n}: {t}   {d}" for n, t, _, h, d, *_ in bad if f"{n}: {t}" not in known]
    print("FAIL" if new else "PASS", "nothing goes wrong that is not written down as known", *new[:60], sep="\n      " if new else " ")
    return int(bool(new) or not fine)


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    os._exit(code)
