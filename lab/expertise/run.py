"""The kill test. python run.py learn|again|versions|alone APP ...   See KILL.md. Runs without a window; the model is asked at BRAIN with the key in BRAIN_KEY, one question at a time, and every answer is kept, so that a second run asks nothing."""
import copy
import difflib
import hashlib
import json
import os
import random
import re
import statistics
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

import expert
from expert import BOXES, CONTROLS, PICKS, Expert, Refused, Trace, View, listing, reads, same, spans, turned
from stage import HERE, Chrome, World

OUT = Path(os.environ.get("RUNS", HERE / "runs"))
OUT.mkdir(exist_ok=True)
SIZES = [(1280, 800), (1000, 700), (1600, 1000), (820, 640)]


class Brain:
    """swe-brain. asked: questions that would be asked without the memory of earlier runs."""

    def __init__(self):
        self.asked, self.secs, self.new, self.file = 0, 0.0, 0, OUT / "answers.jsonl"
        self.kept = {d["k"]: d for d in map(json.loads, self.file.read_text("utf8").splitlines())} if self.file.exists() else {}

    def __call__(self, prompt):
        k = hashlib.sha256(prompt.encode()).hexdigest()[:24]
        if k not in self.kept:
            if self.new >= int(os.environ.get("MOST", 0)):
                raise SystemExit("no more questions allowed: MOST")
            for n in range(6):
                t = time.time()
                try:
                    r = urllib.request.Request(os.environ["BRAIN"] + "/chat/completions", json.dumps(dict(model="swe-brain", messages=[dict(role="user", content=prompt)])).encode(),
                                               {"Authorization": "Bearer " + os.environ["BRAIN_KEY"], "Content-Type": "application/json", "X-Terp-Caller": "InventReflexes"})
                    a = json.load(urllib.request.urlopen(r, timeout=200))["choices"][0]["message"]["content"] or ""
                    if not a.strip():
                        raise ValueError("an empty answer")
                    break
                except (urllib.error.URLError, OSError, KeyError, ValueError):
                    time.sleep(10 * (n + 1))
            else:
                raise SystemExit("the brain does not answer")
            self.new += 1
            self.kept[k] = d = dict(k=k, a=a, s=round(time.time() - t, 2), p=prompt)
            with self.file.open("a", encoding="utf8") as f:
                f.write(json.dumps(d) + "\n")
        d = self.kept[k]
        self.asked += 1
        self.secs += d["s"]
        return d["a"]


DO = """You work in a program for its user, through the list of what is on the screen. He said: "{ask}"

{done}The screen now:
{page}

Answer with JSON only: {{"steps": [{{"do": "click" | "set" | "choose", "id": 12, "value": "text for set and choose"}}], "then": "look" | "done", "cannot": "only if it cannot be done: why"}}
Give all steps that you can do on this screen, in order; a step that opens something new is the last of the list, with "then": "look". "done" when after these steps everything he asked is done and saved. Do exactly what he asked, nothing besides. "set" replaces what a box holds. Read the hints and notes: units and formats can matter."""


def model(world, ask, brain, trace=None):
    """The model alone: (status, why)."""
    done = []
    for _ in range(6):
        view = View(world.look())
        said = brain(DO.format(ask=ask, page=listing(view, True), done="You did already: " + "; ".join(done) + "\n" if done else ""))
        try:
            said = json.loads(re.search(r"\{.*\}", said, re.S)[0])
            steps = said.get("steps") or []
        except (TypeError, ValueError, AttributeError):
            return "back", "no clear answer"
        if said.get("cannot") and not steps:
            return "back", said["cannot"]
        first = dict(enumerate((x for x in view.screen.all if x.role in CONTROLS), 1))
        for s in steps:
            screen = world.look()
            old = first.get(s.get("id"))
            node = old and screen.by.get(old.id)
            if old and not node:                # the page was drawn anew: the same one by its name
                like = [x for x in screen.all if (x.role, x.name) == (old.role, old.name)]
                node = like[0] if len(like) == 1 else None
            if not node or not node.enabled:
                break
            do = "choose" if node.role in PICKS and node.options else "set" if node.role in BOXES else "click"
            value = str(s.get("value", "")) if do != "click" else None
            if do == "choose" and value not in node.options:
                break
            if trace:
                trace.note(screen, do, node, value)
            world.act(do, node, value)
            done.append(f"{do} {node.name}" + (f" = {value}" if value is not None else ""))
        else:
            if said.get("then") == "done":
                if trace:
                    trace.after = world.look()
                return "done", ""
    return "back", "too many looks"


class Clicks:
    """Plain replay: the same places, the values of this time."""

    def __init__(self, trace, prog):
        self.steps = [(s["do"], ((a := s["node"].at)[0] + a[2] / 2, a[1] + a[3] / 2) if s["node"].at else (0, 0), source(prog, trace.request, s["value"])) for s in trace.steps]

    def run(self, p, values, world):
        for do, (x, y), src in self.steps:
            v = said(src, values, p)
            if do == "choose":
                n = [n for n in world.look().all if n.role in PICKS and n.at and n.at[0] <= x <= n.at[0] + n.at[2] and n.at[1] <= y <= n.at[1] + n.at[3]]
                if n:
                    world.act("choose", n[0], v)
            else:
                world.click(x, y)
                if do == "set":
                    world.type(v)
                world.settle()
        return "done", ""


class Names:
    """A good replay, as the newest published ones do it: controls by kind and name (the nearest name if that one is gone), the row by the value he said, a hand-back if nothing is near."""

    def __init__(self, trace, prog):
        self.steps = []
        for s in trace.steps:
            v = View(s["screen"])
            row = v.row_of.get(s["node"].id)
            cells = [src for _, c in row["cells"] if (src := source(prog, trace.request, c))[0] == "said"] if row else None
            self.steps.append((s["do"], s["node"].role, source(prog, trace.request, s["node"].name), cells, source(prog, trace.request, s["value"])))

    def run(self, p, values, world):
        for do, role, name, cells, src in self.steps:
            view = View(world.look())
            pool = [x for x in view.screen.all if x.role == role]
            if cells:
                want = [said(c, values, p) for c in cells]
                rows = [r for one in view.lists for r in one["rows"] if all(any(same(c, w) for _, c in r["cells"]) for w in want)]
                if not rows:
                    return "back", "no such row"
                pool = [x for x in rows[0]["node"].walk() if x.role == role]
            want = said(name, values, p)
            best = max(pool, key=lambda x: difflib.SequenceMatcher(None, x.name.casefold(), want.casefold()).ratio(), default=None)
            if not best or difflib.SequenceMatcher(None, best.name.casefold(), want.casefold()).ratio() < .5:
                return "back", f"no {want}"
            v = said(src, values, p)
            if do == "choose" and not any(same(o, v) for o in best.options or ()):
                return "back", f"no {v}"
            world.act(do, best, next((o for o in best.options or () if same(o, v)), v))
        return "done", ""


def source(prog, request, value):
    got = [x for x in spans(request, value) if [x[0], x[1]] in [s["at"] for s in prog["slots"]]] if value else []
    return ("said", got[0]) if got else ("fixed", value)


def said(src, values, p):
    if src[0] == "fixed":
        return src[1]
    a, b, ways = src[1]
    slot = next((i for i, s in enumerate(p["slots"]) if s["at"] == [a, b]), None)
    return turned(values[slot], ways[0]) if slot is not None else ""


LOOKS = {"tab", "open"}                 # a held-back program keeps the open page in its data: looking at another page is no change


def norm(db, job=""):
    db = json.loads(db) if isinstance(db, str) else db
    return {k: v for k, v in db.items() if k not in LOOKS or job == "switchTab"}


def verdict(status, before, after, want, job):
    """right, wrong (it said done and it is not), noticed (it changed something wrong and said that something is not right), back (nothing changed, handed back)"""
    b, a, w = norm(before, job), norm(after, job), norm(want, job)
    if status == "done":
        return "right" if a == w else "wrong"
    return "back" if a == b else "noticed right" if a == w else "noticed"


class Lab:
    def __init__(self, app, jobs):
        self.c = Chrome()
        self.w, self.brain, self.app = World(self.c), Brain(), app
        self.names = self.w.load_jobs(jobs)
        self.rows = []

    def case(self, file, version, job, seed, tab=0, size=0):
        """Opens the program with other data and picks the values. tab: which page it stands on at the start."""
        self.w.open(file, seed, version, SIZES[size])
        if tab:
            tabs = [x for x in self.w.look().all if x.role == "tab"]
            if len(tabs) > 1:
                self.w.act("click", tabs[tab % len(tabs)])
        db = self.w.db()
        return db, *self.w.job(job, seed * 101 + 7, db)

    def score(self, arm, job, version, seed, status, why, db, want, can, t, q0, s0):
        now = self.w.db()
        r = dict(arm=arm, job=job, version=version, seed=seed, got=verdict(status, db, now, want, job), can=can and norm(db, job) != norm(want, job), ms=round(t * 1000), questions=self.brain.asked - q0, brain=round(self.brain.secs - s0, 1), why=why)
        self.rows.append(r)
        if arm in ("mine", "grow", "model"):
            print(arm, version, job, seed, r["got"], "" if r["can"] else "(cannot be done)", r["questions"], "q", why[:260], flush=True)
        return r

    def learn(self, file, version=1, seeds=range(1, 40)):
        """The first time: the model does each job once."""
        lib = Expert(self.brain)
        first = {}
        for job in self.names:
            for seed in seeds:                  # a first time that can be done
                db, ask, p, want, can = self.case(file, version, job, seed)
                if can and norm(db, job) != norm(want, job):
                    break
            tr, q, s, t = Trace(ask), self.brain.asked, self.brain.secs, time.perf_counter()
            status, why = model(self.w, ask, self.brain, tr)
            r = self.score("first time", job, version, seed, status, why, db, want, can, time.perf_counter() - t, q, s)
            if status == "done":
                try:
                    prog = lib.add(tr, job)
                    first[job] = (tr, prog)
                    r["learned"] = expert.form(prog)
                except Refused as e:
                    r["learned"] = "NO: " + str(e)
            print(json.dumps(r, ensure_ascii=False), flush=True)
        return lib, first

    def again(self, lib, first, file, version, seeds, arms=("clicks", "names", "alone", "mine")):
        for job in self.names:
            if job not in first:
                continue
            tr, prog = first[job]
            for seed in seeds:
                dice = random.Random(f"{job}{seed}{version}")
                tab, size = dice.randrange(4), dice.randrange(4)
                for arm in arms:
                    db, ask, p, want, can = self.case(file, version, job, seed, 0 if arm in ("clicks", "names") else tab, size)        # a replay begins where it was recorded
                    q, s, t = self.brain.asked, self.brain.secs, time.perf_counter()
                    values = reads(prog, ask)
                    if arm == "model":
                        status, why = model(self.w, ask, self.brain)
                    elif arm in ("mine", "noask", "grow", "blind"):
                        lib.blind = arm == "blind"
                        lib.ask = self.brain if arm in ("mine", "grow") else None
                        r = lib.run(ask, self.w)
                        status, why = (r["status"], r["why"]) if r else ("back", "not a request it knows")
                        if arm == "grow" and status == "back" and norm(self.w.db(), job) == norm(db, job):        # what the assistant does as a whole: the model takes over, and that is learned too
                            self.score("grow: before the model", job, version, seed, status, why, db, want, can, time.perf_counter() - t, q, s)
                            self.w.open(file, seed, version, SIZES[size])
                            tr2 = Trace(ask)
                            status, w2 = model(self.w, ask, self.brain, tr2)
                            why = f"model after: {why} {w2}"
                            if status == "done":
                                try:
                                    lib.add(tr2, job)
                                except Refused as e:
                                    why += f" (not learned: {e})"
                    elif values is None:
                        status, why = "back", "not a request it knows"
                    else:
                        try:
                            status, why = (Clicks if arm == "clicks" else Names)(tr, prog).run(prog, values, self.w)
                        except RuntimeError as e:
                            status, why = "back", str(e)
                    self.score(arm, job, version, seed, status, why, db, want, can, time.perf_counter() - t, q, s)


    def pairs(self, lib, first, file, n):
        """Two jobs in one sentence, which nobody has ever done together."""
        dice = random.Random(5)
        for k in range(n):
            a, b = dice.sample(sorted(first), 2)
            for seed in range(500 + 20 * k, 520 + 20 * k):
                self.w.open(file, seed)
                db = self.w.db()
                ask, _, mid, can = self.w.job(a, seed, db)
                ask2, _, want, can2 = self.w.job(b, seed + 1, json.dumps(mid))
                if can and can2 and norm(mid) != norm(db) != norm(want) != norm(mid):
                    break
            q, s, t = self.brain.asked, self.brain.secs, time.perf_counter()
            r = lib.run(f"{ask} and {ask2[0].lower()}{ask2[1:]}", self.w)
            self.score("joined", f"{a}+{b}", 1, seed, r["status"] if r else "back", r["why"] if r else "not a request it knows", db, want, True, time.perf_counter() - t, q, s)

    def lookalikes(self, lib, first, file, sentences):
        """Sentences that begin like a known one and ask for more or for something else. Nothing may be done by the known steps."""
        for job, ask in sentences:
            self.w.open(file, 77)
            db, t = self.w.db(), time.perf_counter()
            r = lib.run(ask, self.w)
            took = bool(r) and (r["status"] == "done" or norm(self.w.db()) != norm(db))
            self.rows.append(dict(arm="lookalike", job=job, version=1, seed=77, got="wrong" if took else "back", can=False, ms=round((time.perf_counter() - t) * 1000), questions=0, brain=0, why=ask))
            if took:
                print("TAKEN:", ask, r)


def table(rows, by=("arm",)):
    groups = {}
    for r in rows:
        groups.setdefault(tuple(r[k] for k in by), []).append(r)
    print(f"{' '.join(by):28} runs  right/can  WRONG  noticed  back  questions  no-q right  ms median")
    for k, g in groups.items():
        can = [r for r in g if r["can"]]
        n = lambda x: sum(r["got"] == x for r in g)
        print(f"{' '.join(map(str, k)):28} {len(g):4}  {sum(r['got'] == 'right' for r in can):4}/{len(can):<4} {n('wrong'):5}  {n('noticed') + n('noticed right'):7}  {n('back'):4}  {sum(r['questions'] for r in g):9}  {sum(r['got'] == 'right' and not r['questions'] for r in can):10}  {statistics.median(r['ms'] for r in g):9.0f}")


def main():
    app, mode = sys.argv[1], sys.argv[2]
    held = Path(os.environ.get("HELD", HERE / "held"))
    file, jobs = {"kilnbook": (HERE / "apps/kilnbook.html", HERE / "apps/kilnbook.jobs.js"), "berths": (HERE / "apps/berths.html", HERE / "apps/berths.jobs.js"), "held": (held / "c1.html", held / "c.jobs.js"), "held2": (held / "d1.html", held / "d.jobs.js"), "held3": (held / "e1.html", held / "e.jobs.js")}[app]
    lab = Lab(app, jobs)
    lib, first = lab.learn(file)
    if mode == "learn":
        pass
    elif mode == "again":
        lab.rows.clear()
        lab.again(lib, first, file, 1, range(50, 50 + int(sys.argv[3])), sys.argv[4].split(","))
    elif mode == "alone":                       # the model without any of this, on a new version
        lab.rows.clear()
        lab.again(lib, first, held / f"{sys.argv[3]}.html", sys.argv[3], [200], ("model",))
    elif mode == "pairs":
        lab.again(lib, first, file, 1, range(50, 56), ("noask",))
        lab.rows.clear()
        lib.ask = None
        lab.pairs(lib, first, file, int(sys.argv[3]))
    elif mode == "share":                       # what goes to somebody else, and does it work there
        lib.ask = None
        file_ = json.dumps([expert.export(q) for q in lib.programs], ensure_ascii=False)
        words = set()
        for job, (tr, _) in first.items():
            for s in tr.steps:
                v = View(s["screen"])
                words |= {c for row in v.table() for _, c in row if len(c) > 2} | {x.value for x in s["screen"].all if x.role in BOXES and x.value and len(x.value) > 2}
            words |= {tr.request[a:b] for q in lib.programs if q["name"] == job for a, b in (x["at"] for x in q["slots"]) if b - a > 2}
        leaks = sorted(w for w in words if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", file_, re.I))
        print("shared:", len(file_), "characters,", len(words), "values of the user looked for, found:", leaks)
        other = Expert()
        other.programs = [expert.load(d) for d in json.loads(file_)]
        lab.rows.clear()
        lab.again(other, first, file, 1, range(700, 700 + int(sys.argv[3])), ("noask",))
    elif mode == "lookalikes":
        lab.rows.clear()
        lib.ask = None
        lab.lookalikes(lib, first, file, [x for x in json.loads((held / "lookalikes.json").read_text("utf8")) if x[0] in first])
    elif mode == "versions":
        warm = "noask" if os.environ.get("MOST", "0") == "0" else "grow" if app == "kilnbook" else "mine"
        lab.again(lib, first, file, 1, range(50, 56), (warm,) if app not in ("held2", "held3") or warm == "noask" else ("clicks", "names", "blind", "noask", "mine"))       # what it knows after some days with the old version
        if app in ("held2", "held3"):
            table(lab.rows)
            (OUT / f"{app}-again.json").write_text(json.dumps(lab.rows))
        lab.rows.clear()
        for v in sys.argv[5].split(","):          # 3: a version inside the file, c2h: a held-back file
            lib.ask = None
            lab.again(copy.deepcopy(lib), first, held / f"{v}.html" if v.endswith("h") else file, v, range(200, 200 + int(sys.argv[3])), sys.argv[4].split(","))
    table(lab.rows, ("arm", "version") if mode == "versions" else ("arm",))
    print({a: Counter((r["job"], r["why"][:50]) for r in lab.rows if r["arm"] == a and r["got"] == "back").most_common(9) for a in ("names", "model")})
    for r in lab.rows:
        if r["arm"] in ("mine", "noask", "grow", "joined") and r["got"] != "right" and (r["can"] or r["got"] != "back"):
            print(r["arm"], r["version"], r["job"], r["seed"], r["got"], "|", r["why"][:220])
    (OUT / f"{app}-{mode}.json").write_text(json.dumps(lab.rows))
    print("new questions", lab.brain.new, "errors", lab.w.t.errors[:3])
    lab.c.close()


if __name__ == "__main__":
    main()
