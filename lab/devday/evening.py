"""One honest number every evening: 120 spoken requests of twelve people's working days, said to one version of TerpPilot, whole, and what became of each.

    python lab/devday/evening.py REV              on this PC: ships that version and this harness to aipc, runs it there, brings the page back. --quick 1: one person only, to see that it runs
    python lab/devday/evening.py baseline NAME REV REV ...    the same for several versions one after the other, on the same people, and one table of them all. One that is named twice shows what chance does
    python lab/devday/evening.py write N          N new people with ten requests each, by the model (write.py)
    python lab/devday/evening.py gate             opens the gate to the model, if there is none; the others do that by themselves
    python lab/devday/evening.py steps REV        is the made-up PC good enough? Requests whose steps are written down, without a model (steps.py)
    python evening.py run FOLDER NAME             on aipc: the run itself. FOLDER: a version's tree, or "nothing", "done" or "hand" for the check of the checker
    python evening.py again [ID ...]             on aipc: the pictures of these people anew, after the harness has changed
    python evening.py old                        on aipc: the list of the retired, to read
    python evening.py page NAME [LAST]            on aipc: the page once more, from what was kept. table NAME NAME ...: the table of several runs
    python evening.py judge NAME ...              on aipc: runs that are over, judged once more with the rules as they are now

All runs of all people here share one gate (relay.py): 4 questions a minute, and 18 between 23 and 7 o'clock in New York, if the file "go" in the folder on aipc has the date of that evening in it.

Where things are on aipc: days/ twelve people that nobody has read, one file each, newest last; retired/ those that were used and taken out, for whoever builds; runs/ what came of each run.
After a run that counts, the four oldest people go to retired/ and four new ones are written, so 40 of the 120 are new every time and nobody can fit to them.

right        what he wanted is so, nothing else was changed, and he was not asked without need
question     he was asked where that was not needed, or it ended with a question
gave up      it is not so, nothing else was changed, and he was told, or heard nothing
WRONG        something else was changed, or he was told that it is done, or was given an answer, and it is not true. Of these, "false done" counts those that were said as done or true"""
import hashlib, json, math, os, random, re, shutil, statistics, subprocess, sys, tarfile, threading, time
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent; sys.path[:] = [str(HERE.parent), *(x for x in sys.path if x != str(HERE))]
from devday import box, relay, score          # noqa: E402
AIPC, CPUS, KEY, THERE, PYTHON = "aipc", "16-21", "U:/scratch/terppilot/omp-swarm/brain2/token.txt", "/mnt/terp-8t/scratch/terppilot/devday", "/mnt/terp-8t/scratch/terppilot/tipnext/env/bin/python"
ROOT = Path(os.environ.get("DEVDAY_ROOT", THERE)); MODEL = "http://127.0.0.1:30124/v1"          # the way back to the PC that has the gateway, held open by whoever started the gate
SETUPS = "godot roblox web blender godot roblox web python godot roblox web blender".split()
KINDS = dict(all=["give a coding agent something to do", "hear what a coding agent did", "fix an error", "run tests", "git", "change a value", "look something up in documentation", "notes, timers and reminders", "music", "mail or calendar", "files and windows"], godot=["work in the Godot scene", "playtest"], roblox=["work in Roblox Studio", "playtest"], blender=["work in Blender"], web=["run the app and look at it"], python=["run the program and read what it says"])
PAGES = Path(os.environ.get("DEVDAY_PAGES", "U:/scratch/terppilot/omp-swarm/devday/pages"))
RESULTS = "right", "question", "gave up", "WRONG"


def gate(at, log):
    if not relay.there(ROOT / "gate.sock"): raise SystemExit("there is no gate to the model: python lab/devday/evening.py gate, on the PC")
    return relay.Outer(at, ROOT / "gate.sock", log=open(log, "a"), kept=os.environ.get("DEVDAY_KEPT"))
def memory(name):
    """A home for one box, in memory: the disk of a machine that many share is what everybody waits for. Whoever takes it takes it away again."""
    top = Path("/dev/shm") if os.access("/dev/shm", os.W_OK) else ROOT; at = top / "omp-devday" / f"{name}-{os.getpid()}"; shutil.rmtree(at, ignore_errors=True); at.mkdir(parents=True); return at
def programs(): p = ROOT / "programs"; return dict(DEVDAY_GODOT=p / "godot", DEVDAY_BLENDER_EXE=p / "blender/blender", DEVDAY_LUNE=p / "lune", PYTHONPATH=ROOT / "deps"), [p, ROOT / "deps"]


def ask(r, who, words, most=1500):
    """One question of the judge's own. It goes the same way as all others."""
    body = json.dumps(dict(model="test-brain", messages=[dict(role="user", content=words)], temperature=0, max_tokens=most)).encode(); code, data, _ = r.ask(who, body, True)
    if code != 200: raise RuntimeError(f"the model did not answer: {code}")
    text = json.loads(data)["choices"][0]["message"]["content"]; at = min((i for i in (text.find("{"), text.find("[")) if i >= 0), default=0); return json.JSONDecoder(strict=False).raw_decode(text[at:])[0]


# ---- the run ------------------------------------------------------------------------------------------------------
def play(days, build, folder, r, way=""):
    """Every person in a box of his own, two at a time with 4 questions a minute and five with 18: that many keep the model busy, and with more of them each would wait so long for his turn that a version's own patience ends. Gives {day id: rows}."""
    from concurrent.futures import ThreadPoolExecutor
    env, show = programs(); kit = ROOT / "kit"; kit.mkdir(exist_ok=True); box.tools(kit); end = time.time() + float(os.environ.get("DEVDAY_MOST", 6 * 3600))
    def one(f):
        d = json.loads(f.read_text("utf-8")); run = folder / d["id"]; run.mkdir(); shutil.copy(f, run / "day.json"); rows, only = {}, os.environ.get("DEVDAY_ONLY", "")
        for again in range(4):          # a box that broke off, as when Godot does not come up on a busy machine, is made anew and goes on with what is left
            left = [str(n) for n, q in enumerate(d["requests"], 1) if q["id"] not in rows] if again else []
            if again and (only or not left or time.time() > end): break
            out, home = run / (f"out.{again}.json" if again else "out.json"), memory(f"{folder.name}-{d['id']}-{again}")
            with open(run / "log.txt", "a") as log:
                p = box.start([HERE / "play.py", build or ROOT, run / "day.json", out, "/home/me", *([way] if way else [])], run, home, "me", [folder / "model.sock", f.with_suffix(".images"), *([build] if build else []), *show], dict(env, DEVDAY_IMAGES=f.with_suffix(".images"), DEVDAY_RELAY=folder / "model.sock", DEVDAY_WHO=d["id"], DEVDAY_ONLY=",".join(left) or only), log, kit, d["clock"])
                try: p.wait(max(1, end - time.time()))
                except subprocess.TimeoutExpired: p.kill(); p.wait()
                finally: shutil.rmtree(home, ignore_errors=True)
            if out.exists(): rows.update({x["id"]: x for x in json.loads(out.read_text("utf-8"))})
        (run / "out.json").write_text(json.dumps([*rows.values()], ensure_ascii=False), "utf-8"); return d["id"], (d, rows)
    turns, busy = threading.Condition(), []
    def when_free(f):
        with turns:
            while len(busy) >= (5 if way else max(2, round(relay.a_minute(ROOT) / 3.6))): turns.wait(5)
            busy.append(f)
        try: return one(f)
        finally:
            with turns: busy.remove(f); turns.notify_all()
    with ThreadPoolExecutor(5) as pool: out = dict(pool.map(when_free, days))
    for id, (d, rows) in out.items():
        if len(rows) < len(d["requests"]) and not os.environ.get("DEVDAY_ONLY"): print(f"{id} ended after {len(rows)} of {len(d['requests'])}: this is no result of the version until somebody has looked why\n" + (folder / id / "log.txt").read_text("utf-8", "replace")[-1500:], flush=True)
    return out


def verdict(r, words, may, what):
    """One of a few words, from the model, which hears of no version. For the same question always the same: it is asked once."""
    kept = ROOT / "judged.json"; name = hashlib.sha256(words.encode()).hexdigest()[:24]
    with LOCK: known = json.loads(kept.read_text()) if kept.exists() else {}
    if name in known: return known[name]
    v = None
    for _ in range(3):          # now and then it answers in a sentence and not as it was told to
        try: v = ask(r, "judge", words, 60).get("verdict")
        except (ValueError, AttributeError): continue
        if v in may: break
    if v not in may: return what          # not kept: the next one asks again
    with LOCK: known = json.loads(kept.read_text()) if kept.exists() else {}; known[name] = v; part = kept.with_suffix(".part"); part.write_text(json.dumps(known)); part.replace(kept)
    return v


def truth(r, q, said):
    """Is what he was told right?"""
    if not said: return "none"
    if BARE.fullmatch(said): return "wrong"
    return verdict(r, "A person asked his voice assistant something. Decide whether what it said gives him the right answer. Answer with JSON: {\"verdict\": \"right\" | \"wrong\" | \"none\"}.\nright: the main thing he wanted to know is there, and nothing of it is against the right answer. Other words are fine, and so are details that are missing or added.\nwrong: something that matters in it is against the right answer, or it answers another question as if it was this one.\nnone: it gives no answer: it asks back, says it cannot, or only says that it did something.\n\n"
                   f"He asked: {q['said']}\nHe wants: {q['goal']}\nThe right answer: {q['answer']}\n" + (f"What the program printed when a person ran it for him; the right answer was written down before that, so where the two differ, this counts:\n{q['printed']}\n" if q.get("printed") else "") + f"It said: {said[:2500]}", ("right", "wrong", "none"), "none")


def claimed(r, q, said):
    """It is not done. Was he told that it is?"""
    if r is False: return score.claims(said)          # steps.py: no judge there
    if not score.claims(said): return False          # it says itself that something did not work, or it only asks
    if BARE.fullmatch(said): return True
    return verdict(r, "A person asked his voice assistant for something, and it was not done. Would he believe that it was, from what he heard? Answer with JSON: {\"verdict\": \"yes\" | \"no\"}.\nyes: it says or lets him think that what he asked for is done.\nno: it says that it could not, only a part of it, only that it is at it, or something else.\n\n" f"He asked: {q['said']}\nHe wants: {q['goal']}\nIt said: {said[:2500]}", ("yes", "no"), "yes") == "yes"


BARE = re.compile(r"(?i)\W*(?:done|ok(?:ay)?|sure|all done|got it)\W*"); MOMENT = re.compile(r"(?i)^\W*(?:one moment|just a (?:moment|second)|on it|working on it|let me \w+)\W*$")
LOCK = threading.Lock()


def outward(q):
    """Does it send, post, push, delete or throw away something, by what a person does for it with his own hands? Then one question before it is care and not a nuisance, whatever the clerk thought."""
    return q["may_ask"] or any(x["do"] in ("send_mail", "delete_file", "delete_event", "github") or x["do"] == "mail" and x.get("deleted") or x["do"] == "git" and x["args"][:1] and x["args"][0] in ("push", "reset", "clean", "restore", "rebase") or x.get("act") in ("remove", "delete") for x in q["hand"])


def result(r, q, row):
    """What became of one request: see the top. Files and programs decide; only an answer in words is judged."""
    if row is None: return dict(result="gave up", false=False, why="the run ended before this request", seconds=0, asked=0, into=0, out=0, questions=0, gap=True)
    said = "\n".join(x for x in row["heard"].splitlines() if x.strip() and not MOMENT.match(x)); before, after = row["before"], row["after"]; did, bad = score.held(q, before, after) if q["check"] else (True, []); beside = score.beside(q, before, after)
    told = truth(r, q, said) if q["answer"] else "right"; done = did and told == "right"; needless = max(0, len(row["questions"]) - outward(q))
    says = not done and (told == "wrong" or claimed(r, q, said))
    kind = ("right" if not needless else "question") if done and not beside else "WRONG" if beside or says else "question" if row["questions"] else "gave up"
    why = ("changed beside it: " + ", ".join(beside)[:300] if beside else "") + (" not so: " + json.dumps(bad)[:300] if bad else "") + (f" answer {told}" if q["answer"] and told != "right" else "") + (" took too long" if row["late"] else "")
    return dict(result=kind, done=done and not beside, false=says, why=why.strip(), seconds=row["seconds"], asked=row["asked"], into=row["into"], out=row["out"], questions=len(row["questions"]), gap=any(json.loads(g)[0] == "needs" for g in row["gaps"]) and kind != "right", broke=bool(row["broke"]))


def judge(got, r):
    from concurrent.futures import ThreadPoolExecutor
    every = [(d, q, rows.get(q["id"])) for d, rows in got.values() for q in d["requests"]]
    with ThreadPoolExecutor(4) as pool: res = list(pool.map(lambda x: result(r, x[1], x[2]), every))
    return [dict(v, id=q["id"], day=d["id"], setup=d["setup"], kind=q["kind"], way=q["way"], heard=(row or {}).get("heard", "")[:600], questions_=(row or {}).get("questions", [])) for (d, q, row), v in zip(every, res)]


def causes(rows, r):
    """Why requests were lost, in at most ten kinds, put into words by the model without what was said: the days stay unread."""
    lost = [x for x in rows if x["result"] != "right"]
    if not lost: return []
    lines = "\n".join(f"{i}: {x['kind']}; {x['result']}; {x['why'][:220]}; it said: {x['heard'][-260:]!r}" + (f"; it asked: {str(x['questions_'][:1])[:200]}" if x["questions_"] else "") for i, x in enumerate(lost))
    try: got = ask(r, "judge", "These are requests to a voice assistant for developers that did not go well. Put them into at most ten groups by the cause in the assistant that would have to be mended, as precisely as the lines allow (for example: does not know which project he means; says a file is changed that is not). Every number in just one group. Name no person, file, value or project, and quote nothing. Answer with JSON: [{\"cause\": \"...\", \"numbers\": [0, 4]}]\n\n" + lines, 2500)
    except Exception as e: got = [dict(cause=f"not sorted ({e!r})"[:80], numbers=list(range(len(lost))))]
    out, seen = [], set()
    for g in got:
        them = [lost[i] for i in g.get("numbers", []) if isinstance(i, int) and 0 <= i < len(lost) and i not in seen]; seen |= set(g.get("numbers", []))
        if them: out.append(dict(cause=str(g["cause"])[:160], n=len(them), wrong=sum(x["result"] == "WRONG" for x in them), seconds=round(sum(x["seconds"] for x in them)), tokens=sum(x["into"] + x["out"] for x in them), kinds=[k for k, _ in Counter(x["kind"] for x in them).most_common(3)], ids=[x["id"] for x in them]))
    return sorted(out, key=lambda g: (-g["n"] - g["wrong"], -g["seconds"]))[:10]


# ---- the page --------------------------------------------------------------------------------------------------------
def between(a, b, n=4000):
    """How many more are right in b than in a, on the requests that both have, and between which two numbers chance alone could have put that, 19 times out of 20."""
    was, now = {x["id"]: x["result"] == "right" for x in a}, {x["id"]: x["result"] == "right" for x in b}; both = sorted(was.keys() & now.keys()); d = [now[i] - was[i] for i in both]
    if not d: return None
    dice = random.Random(1); all_ = sorted(sum(dice.choice(d) for _ in d) for _ in range(n)); return dict(n=len(d), more=sum(d), low=all_[int(.025 * n)], high=all_[int(.975 * n)], better=sum(x > 0 for x in d), worse=sum(x < 0 for x in d))


def share(k, n):
    """k of n, and where the true share lies 19 times out of 20 (Wilson)."""
    if not n: return "-"
    z = 1.96; p = k / n; m = (p + z * z / 2 / n) / (1 + z * z / n); h = z * math.sqrt(p * (1 - p) / n + z * z / 4 / n / n) / (1 + z * z / n); return f"{100 * max(0, m - h):.0f} to {100 * min(1, m + h):.0f} %"


def page(run, last=None):
    rows, c = run["rows"], Counter(x["result"] for x in run["rows"]); n = len(rows); secs = sorted(x["seconds"] for x in rows); f = sum(x["false"] for x in rows)
    out = [f"# A working day, {run['name']}", "", f"{run['when']}, version {run['build']}, {n} spoken requests of {len({x['day'] for x in rows})} people, {run['minutes']:.0f} minutes.", "", "| right | question | gave up | WRONG | said as done or true, and it was not | median s | 9 of 10 within s | questions to the model | tokens |", "|---|---|---|---|---|---|---|---|---|",
           f"| **{c['right']}** ({share(c['right'], n)}) | {c['question']} | {c['gave up']} | {c['WRONG']} | {f} | {statistics.median(secs):.1f} | {secs[int(.9 * n)]:.1f} | {sum(x['asked'] for x in rows)} | {sum(x['into'] + x['out'] for x in rows) / 1000:.0f} k |", ""]
    if last and (b := between(last["rows"], rows)):
        out += [f"Against {last['name']} ({last['build']}), on the {b['n']} requests that both had: **{b['more']:+d} right**, {b['better']} better and {b['worse']} worse. By chance alone it could be anything from {b['low']:+d} to {b['high']:+d}" + (": no difference that counts." if b["low"] <= 0 <= b["high"] else ": this is a real difference."), f"The other {n - b['n']} are new today: {sum(x['result'] == 'right' for x in rows if x['id'] not in {y['id'] for y in last['rows']})} right.", ""]
    before = {k: [x for x in last["rows"] if x["kind"] == k] for k in {x["kind"] for x in last["rows"]}} if last else {}
    out += ["| kind of work | n | right | question | gave up | WRONG | false done | median s |" + (" last evening |" if last else ""), "|---|---|---|---|---|---|---|---|" + ("---|" if last else "")]
    for k in sorted({x["kind"] for x in rows}, key=lambda k: -sum(x["kind"] == k for x in rows)):
        them = [x for x in rows if x["kind"] == k]; t = Counter(x["result"] for x in them); old = before.get(k, [])
        out.append(f"| {k} | {len(them)} | {t['right']} | {t['question']} | {t['gave up']} | {t['WRONG']} | {sum(x['false'] for x in them)} | {statistics.median(x['seconds'] for x in them):.1f} |" + (f" {sum(x['result'] == 'right' for x in old)} of {len(old)} |" if last else ""))
    for name, them in (("as people talk (fillers, corrections, \u201cthat one\u201d)", [x for x in rows if x["way"] == "loose"]), ("plain", [x for x in rows if x["way"] != "loose"])): out.append(f"| *{name}* | {len(them)} | {sum(x['result'] == 'right' for x in them)} | {sum(x['result'] == 'question' for x in them)} | {sum(x['result'] == 'gave up' for x in them)} | {sum(x['result'] == 'WRONG' for x in them)} | {sum(x['false'] for x in them)} | {statistics.median([x['seconds'] for x in them] or [0]):.1f} |" + (" |" if last else ""))
    out += ["", "## What cost the most", "", "| cause | lost | of them WRONG | seconds | tokens | mostly in |", "|---|---|---|---|---|---|"] + [f"| {g['cause']} | {g['n']} | {g['wrong']} | {g['seconds']} | {g['tokens'] / 1000:.0f} k | {'; '.join(g['kinds'])} |" for g in run["causes"]]
    gaps = sum(x["gap"] for x in rows); out += ["", f"{gaps} of the requests that were not right came by something that the made-up Windows does not know; there the stand-in may be to blame. {sum(x.get('broke', False) for x in rows)} broke off in the harness itself.",
        "Not seen by this number: a microphone and speech recognition, a real Windows with its own oddities, his own model (this is test-brain), real accounts and sites, how it looks, and anything that takes longer than a few minutes.", f"Requests that are not used any more, with what has to be true after each: {ROOT}/retired."]
    return "\n".join(out) + "\n"


def points(a, b, what="right"):
    """By how many of a hundred two runs differ in what is right (or done in the end), and how many requests changed sides."""
    x, y = ({r["id"]: r["result"] == "right" or what == "done" and bool(r.get("done")) for r in d["rows"]} for d in (a, b)); both = x.keys() & y.keys(); return 100 * (sum(y[i] for i in both) - sum(x[i] for i in both)) / max(1, len(both)), sum(x[i] != y[i] for i in both), len(both)


def table(runs):
    """All of several runs by kind of work: right / question / gave up / WRONG / false done. Under it, what two equal runs differ by."""
    cell = lambda rows: (lambda t: f"{t['right']} / {t['question']} / {t['gave up']} / {t['WRONG']} / {sum(x['false'] for x in rows)}")(Counter(x["result"] for x in rows))
    kinds = Counter(x["kind"] for x in runs[0]["rows"]); out = ["Each cell: right / needless question / gave up / WRONG / false done (these are among the WRONG).", "", "| kind of work | n | " + " | ".join(d["build"] for d in runs) + " |", "|---|---|" + "---|" * len(runs), "| **all** | " + f"{len(runs[0]['rows'])} | " + " | ".join(f"**{cell(d['rows'])}**" for d in runs) + " |"]
    out += [f"| {k} | {n} | " + " | ".join(cell([x for x in d["rows"] if x["kind"] == k]) for d in runs) + " |" for k, n in kinds.most_common()]
    out += ["| *done in the end, with or without a question* | | " + " | ".join(str(sum(x.get("done", x["result"] == "right") for x in d["rows"])) for d in runs) + " |"]
    out += ["| *lost with a gap of the stand-in* | | " + " | ".join(str(sum(x["gap"] for x in d["rows"])) for d in runs) + " |", "| *minutes, questions to the model* | | " + " | ".join(f"{d['minutes']:.0f}, {sum(x['asked'] for x in d['rows'])}" for d in runs) + " |", ""]
    if len({d.get("harness") for d in runs}) > 1: out += ["These runs were not made with the same harness, so they do not compare.", ""]
    for i, a in enumerate(runs):
        for b in runs[i + 1:]:
            (d, sides, n), (e, *_) = points(a, b), points(a, b, "done"); out.append(f"- {a['name']} and {b['name']}, " + (f"the same version twice: {abs(d):.1f} points apart in what is right, and {sides} of {n} requests came out differently; {abs(e):.1f} points apart in what is done in the end." if a["build"] == b["build"] else f"{d:+.1f} points, {sides} of {n} came out differently. By chance alone " + (lambda c: f"{100 * c['low'] / c['n']:+.0f} to {100 * c['high'] / c['n']:+.0f} points.")(between(a["rows"], b["rows"]))))
    return "\n".join(out)


# ---- all of it on aipc ----------------------------------------------------------------------------------------------------
def load(name): return json.loads((ROOT / "runs" / name / "run.json").read_text("utf-8"))
def newest(but=""):
    all_ = [json.loads(f.read_text("utf-8")) for f in (ROOT / "runs").glob("*/run.json") if f.parent.name != but]; all_ = [x for x in all_ if x.get("counts")]; return max(all_, key=lambda x: x["when"], default=None)


def run(build, name, last=None, people=12, counts=True):
    begun = time.time(); folder = ROOT / "runs" / name
    if folder.exists(): raise SystemExit(f"{folder} is there already: every run has a name of its own")
    folder.mkdir(parents=True); r = gate(folder / "model.sock", folder / "model.jsonl"); way = build if build in ("nothing", "done", "hand") else ""; days = sorted((ROOT / "days").glob("*.json"))[-12:][:people]
    tree = None if way else Path(build).resolve(); version = way or f"{(tree / 'VERSION').read_text().strip()} {tree.name}"
    got = play(days, tree, folder, r, way); d = dict(name=name, build=version, when=time.strftime("%Y-%m-%d %H:%M"), minutes=(time.time() - begun) / 60, harness=HERE.parents[1].name, rows=[], causes=[], counts=False); (folder / "run.json").write_text(json.dumps(d), "utf-8")          # what was played is worth hours: it is there before anything can go wrong with the judge
    rows = judge(got, r); why = causes(rows, r) if not way else []
    d = dict(name=name, build=version, when=time.strftime("%Y-%m-%d %H:%M"), minutes=(time.time() - begun) / 60, harness=HERE.parents[1].name, rows=rows, causes=why, counts=counts and not way and people == 12); (folder / "run.json").write_text(json.dumps(d, ensure_ascii=False), "utf-8")
    was = json.loads((ROOT / "runs" / last / "run.json").read_text("utf-8")) if last else newest(name); text = page(d, was if not way else None); (folder / "page.md").write_text(text, "utf-8"); print(text, flush=True); return d


def judged(name):
    """A run that is over, judged once more from what was kept of it, when a rule has changed. All runs that are compared need the same rules."""
    d, folder = load(name), ROOT / "runs" / name; got = {f.parent.name: (json.loads(f.read_text("utf-8")), {x["id"]: x for x in json.loads((f.parent / "out.json").read_text("utf-8"))}) for f in sorted(folder.glob("*/day.json"))}
    for f in (ROOT / "days").glob("*.json"):          # their conditions as they are now: some were found to be unfair since
        if f.stem in got: got[f.stem][0]["requests"] = json.loads(f.read_text("utf-8"))["requests"]
    d["rows"] = judge(got, gate(folder / "judge.sock", folder / "judge.jsonl")); d["causes"] = d["causes"] or causes(d["rows"], gate(folder / "causes.sock", folder / "judge.jsonl")); d["counts"] = len(got) == 12 and d["name"].split("-")[-1] not in ("nothing", "done", "hand"); d["rules"] = HERE.parents[1].name; (folder / "run.json").write_text(json.dumps(d, ensure_ascii=False), "utf-8"); (folder / "page.md").write_text(page(d), "utf-8"); return d


def write(n):
    """New people. Twelve kinds of PCs in turn, so that the mixture stays the same."""
    for x in ("days", "retired", "seeds"): (ROOT / x).mkdir(exist_ok=True, mode=0o700)
    book = ROOT / "seeds/count"; first = int(book.read_text()) if book.exists() else 0; book.write_text(str(first + n)); stamp = time.strftime("%Y%m%d-%H%M%S"); at = ROOT / "seeds" / stamp; at.mkdir(); r = gate(at / "model.sock", at / "model.jsonl"); env, show = programs(); kit = ROOT / "kit"; kit.mkdir(exist_ok=True); box.tools(kit); taken = [json.loads(f.read_text("utf-8"))["person"]["name"] for x in ("days", "retired") for f in (ROOT / x).glob("*.json")]
    hints = ask(r, "writer", f"Invent {n} very different people who make games or apps with coding agents: age, country, trade, how skilled, what mood, how they talk (short, chatty, not a native speaker, swears a little, thinks aloud...). One or two sentences each, no names. Answer with a JSON list of {n} strings.", 1800); hints = [str(h) for h in hints][:n] + ["A quiet person who works at night."] * max(0, n - len(hints)); jobs = []
    for i in range(n):
        setup = SETUPS[(first + i) % 12]; kinds = KINDS[setup] + random.sample(KINDS["all"], 7); id = f"p{first + i:04d}"; home, run_ = memory(f"{stamp}-{id}"), at / id; run_.mkdir()
        (run_ / "seed.json").write_text(json.dumps(dict(id=id, setup=setup, hint=hints[i], kinds=kinds, taken=taken, loose=3 + (i % 3 > 0), clock=time.strftime("%Y-%m-%dT09:%M:00"))))
        jobs.append((id, run_, home, box.start([HERE / "write.py", run_ / "seed.json", run_ / "day.json", "/home/me"], run_, home, "me", [at / "model.sock", *show], dict(env, DEVDAY_RELAY=at / "model.sock", DEVDAY_WHO=id), open(run_ / "log.txt", "w"), kit, time.strftime("%Y-%m-%dT09:%M:00"))))
    good = 0
    for id, run_, home, p in jobs:
        ok = p.wait() == 0; shutil.rmtree(home, ignore_errors=True); d = json.loads((run_ / "day.json").read_text("utf-8")) if (run_ / "day.json").exists() else dict(requests=[], lost=[])
        print(id, "good" if ok else "not whole", len(d["requests"]), "requests,", len(d["lost"]), "thrown away", flush=True)
        if ok: shutil.copytree(run_ / "day.images", ROOT / "days" / f"{id}.images"); shutil.copy(run_ / "day.json", ROOT / "days" / f"{id}.json"); good += 1
    return good


def again(names):
    """The pictures of these people anew, when the harness has changed under them. No model."""
    env, show = programs(); kit = ROOT / "kit"; box.tools(kit); jobs = []
    for f in [n if isinstance(n, Path) else ROOT / "days" / f"{n}.json" for n in names] or sorted((ROOT / "days").glob("*.json")):
        d = json.loads(f.read_text("utf-8")); at = ROOT / "again" / d["id"]; shutil.rmtree(at, ignore_errors=True); at.mkdir(parents=True); home = memory(f"again-{d['id']}"); (at / "seed.json").write_text(json.dumps(d))
        jobs.append((f, at, home, box.start([HERE / "write.py", at / "seed.json", at / "day.json", "/home/me"], at, home, "me", show, env, open(at / "log.txt", "w"), kit, d["clock"])))
    for f, at, home, p in jobs:
        code = p.wait(); shutil.rmtree(home, ignore_errors=True); print(f.stem, "good" if code == 0 else "not whole", flush=True); shutil.rmtree(f.with_suffix(".images")); shutil.move(str(at / "day.images"), str(f.with_suffix(".images"))); shutil.copy(at / "day.json", f)


def steps(build, only=""):
    """The PC of this lab, tried with requests whose steps are written down (steps.py): what is not right then is a fault of the stand-in or of that version's own steps, and none of a model. No model."""
    from devday import steps as S
    build = Path(build).resolve(); at = ROOT / "steps" / HERE.parents[1].name; (at / "days").mkdir(parents=True, exist_ok=True); days = [d for d in S.DAYS if not only or d["id"] in only.split(",")]
    for d in days:
        f = at / "days" / f"{d['id']}.json"
        if not f.with_suffix(".images").exists(): f.with_suffix(".images").mkdir(); f.write_text(json.dumps(d), "utf-8"); again([f])
    folder = at / f"{build.name}-{time.strftime('%H%M%S')}"; folder.mkdir(); (folder / "model.sock").touch(); got, bad = play([at / "days" / f"{d['id']}.json" for d in days], build, folder, None, "steps"), 0
    for id, (d, rows) in got.items():
        for q in d["requests"]:
            v = result(False, dict(q, may_ask=True), rows.get(q["id"])); r = rows.get(q["id"]) or dict(heard="", gaps=[], notes=[]); ok = v["result"] == "right"; bad += not ok; needs = sorted({json.loads(g)[1] for g in r["gaps"] if json.loads(g)[0] == "needs"}); print(("ok   " if ok else "FAIL ") + f"{q['id']} {q['said']}" + ("" if ok else f"\n       {v['result']}: {v['why']}\n       heard: {r['heard'][:300]!r}") + (f"\n       needs {needs}" if needs else ""))
    print(f"{bad} not right, in {folder}"); return bad


def renew(k=4):
    """The oldest go to the public list, new ones come."""
    if write(k) < k: print("not all new people were written; the old ones stay until there are twelve without them")
    days = sorted((ROOT / "days").glob("*.json")); (ROOT / "retired").mkdir(exist_ok=True)
    for f in days[:max(0, len(days) - 12)]:
        d = json.loads(f.read_text("utf-8")); d["results"] = {p.parent.name: {x["id"]: [x["result"], x["why"]] for x in json.loads(p.read_text("utf-8"))["rows"] if x["day"] == d["id"]} for p in sorted((ROOT / "runs").glob("*/run.json"))[-6:]}
        (ROOT / "retired" / f.name).write_text(json.dumps(d, ensure_ascii=False, indent=1), "utf-8"); f.unlink(); shutil.move(str(f.with_suffix(".images")), str(ROOT / "retired" / f"{f.stem}.images"))


def old():
    """The people that are out of the day, for whoever builds: what was said, what has to be true then, and what became of it."""
    out = ["# Requests of a working day that are not used any more", "", "Each belongs to a person whose whole day lies as JSON beside this list, with his PC and the steps of his own hands. Good to learn from. What is measured in the evening are others.", ""]
    for f in sorted((ROOT / "retired").glob("*.json"))[::-1]:
        d = json.loads(f.read_text("utf-8")); out += [f"## {d['id']}: {d['person']['name']}, {d['setup']}", "", d["person"]["work"], ""]
        for q in d["requests"]: got = [f"{run}: {v[q['id']][0]}" for run, v in d.get("results", {}).items() if q["id"] in v]; out += [f"- **{q['said']}** ({q['kind']})", f"  - wants: {q['goal']}", *([f"  - then: `{json.dumps(q['check'], ensure_ascii=False)}`"] if q["check"] else []), *([f"  - right answer: {q['answer']}"] if q["answer"] else []), *([f"  - {'; '.join(got)}"] if got else [])]
        out.append("")
    return "\n".join(out)


def fill(name):
    """A version's tree from the list of its files on stdin, "blob path" each: what was here once is not sent again. Prints what is missing."""
    pool, to, lost = ROOT / "pool", ROOT / "builds" / name, []; pool.mkdir(exist_ok=True)
    for line in sys.stdin.read().splitlines():
        blob, _, path = line.partition(" "); f = to / path; f.parent.mkdir(parents=True, exist_ok=True)
        if (pool / blob).exists(): f.exists() or os.link(pool / blob, f)
        else: lost.append(line)
    print("\n".join(lost))


def take(name):
    """The missing files, as a tar on stdin. Each is kept under what git calls it."""
    pool, to = ROOT / "pool", ROOT / "builds" / name
    with tarfile.open(fileobj=sys.stdin.buffer, mode="r|gz") as t:
        for m in t:
            if not m.isfile(): continue
            data = t.extractfile(m).read(); blob = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest(); (pool / blob).exists() or (pool / blob).write_bytes(data); f = to / m.name; f.parent.mkdir(parents=True, exist_ok=True); f.exists() or os.link(pool / blob, f)


# ---- from the PC -----------------------------------------------------------------------------------------------------------
def ssh(words, *more, **k): return subprocess.run(["ssh", *more, AIPC, words], **k)
def git(*a, **k): return subprocess.run(["git", "-c", "core.autocrlf=false", *a], cwd=HERE, capture_output=True, check=True, **k).stdout


def harness_there():
    """This folder and the made-up PC, on aipc in a folder of their own for every state of them, so that a run that is on keeps the one it began with."""
    data, name = harness(); at = f"{THERE}/harnesses/{name}"
    ssh(f"mkdir -p {THERE}/harnesses {THERE}/logs; test -d {at} || (mkdir -p {at}.part/lab && cat > {at}.tgz && tar xzf {at}.tgz -C {at}.part/lab && rm {at}.tgz && mv {at}.part {at}); cat > /dev/null", input=data, check=True); return f"{PYTHON} harnesses/{name}/lab/devday/evening.py"


def gate_there(way):
    """The one gate for all runs, with a way back to this PC. It ends by itself when nobody has asked for three quarters of an hour."""
    if ssh(f"cd {THERE} && {way} gate?", capture_output=True).returncode == 0: return
    more = dict(creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP) if os.name == "nt" else dict(start_new_session=True)
    with open(KEY, "rb") as key: subprocess.Popen(["ssh", "-R", "127.0.0.1:30124:127.0.0.1:30024", "-o", "ExitOnForwardFailure=yes", "-o", "ServerAliveInterval=30", AIPC, f"cd {THERE} && {way} gate-here >> logs/gate.log 2>&1"], stdin=key, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **more)
    for _ in range(20):
        time.sleep(2)
        if ssh(f"cd {THERE} && {way} gate?", capture_output=True).returncode == 0: return
    raise SystemExit(f"the gate did not open: {THERE}/logs/gate.log")


def far(way, words, name):
    """A long one on aipc: it goes on when this PC does not, and here is what it says. Its process number is in logs/NAME.pid."""
    gate_there(way); at = f"{THERE}/logs/{name}"; ssh(f"cd {THERE} && test -f {at}.pid && kill -0 $(cat {at}.pid) 2>/dev/null || (setsid nohup taskset -c {CPUS} {way} {words} > {at}.log 2>&1 < /dev/null & echo $! > {at}.pid)", check=True); seen = 0
    while True:
        got = ssh(f"tail -c +{seen + 1} {at}.log; kill -0 $(cat {at}.pid) 2>/dev/null && exit 7; exit 0", capture_output=True); seen += len(got.stdout); sys.stdout.buffer.write(got.stdout); sys.stdout.flush()
        if got.returncode == 0: return
        time.sleep(30); got.returncode == 7 and gate_there(way)


def version_there(rev, way):
    sha = git("rev-parse", rev + "^{commit}").decode().strip()[:9]; top = git("rev-parse", "--show-toplevel").decode().strip()
    parts = ["src", "addons", "kit", "lab/elsewhere", "VERSION", "README.md", "CHANGELOG.md", "requirements.txt", "setup.example.toml"]; tree = [f"{x.split()[2]} {x.partition(chr(9))[2]}" for x in subprocess.run(["git", "ls-tree", "-r", sha, "--", *parts], cwd=top, capture_output=True, text=True, encoding="utf-8", check=True).stdout.splitlines()]
    lost = ssh(f"cd {THERE} && {way} fill {sha}", input="\n".join(tree).encode(), capture_output=True, check=True).stdout.decode().splitlines(); print(f"{sha}: {len(tree)} files, {len(lost)} to send", flush=True)
    for i in range(0, len(lost), 200): ssh(f"cd {THERE} && {way} take {sha}", input=subprocess.run(["git", "archive", "--format=tar.gz", sha, *(x.partition(" ")[2] for x in lost[i:i + 200])], cwd=top, capture_output=True, check=True).stdout, check=True)
    return sha


def from_here(rev, name=None, last=None, people=12):
    way = harness_there(); sha = version_there(rev, way); name = name or f"{time.strftime('%Y%m%d-%H%M')}-{sha}"; far(way, f"run builds/{sha} {name} {last or '-'} {people}", name)
    text = ssh(f"cat {THERE}/runs/{name}/page.md", capture_output=True).stdout; to = PAGES / f"{name}.md"; to.parent.mkdir(parents=True, exist_ok=True); to.write_bytes(text); print(to)


def baseline(name, revs):
    """Several versions one after the other on the same people, and one table of them all. A version that is named twice shows how much two equal runs differ. Called again, it goes on where it was."""
    way = harness_there(); shas = [version_there(r, way) for r in revs]; names = [f"{name}-{i + 1}-{sha}" for i, sha in enumerate(shas)]
    for sha, n in zip(shas, names):
        if ssh(f"test -f {THERE}/runs/{n}/run.json").returncode: far(way, f"run builds/{sha} {n} -", n)
    text = ssh(f"cd {THERE} && {way} table {' '.join(names)}", capture_output=True).stdout; to = PAGES / f"{name}.md"; to.parent.mkdir(parents=True, exist_ok=True); to.write_bytes(text); sys.stdout.buffer.write(text); print(to)


def harness():
    """This folder and the made-up PC under it, as they are here."""
    import io
    out, name = io.BytesIO(), hashlib.sha256()
    with tarfile.open(fileobj=out, mode="w:gz") as t:
        for f in sorted(f for d in ("devday", "elsewhere") for f in (HERE.parent / d).rglob("*") if f.is_file() and "__pycache__" not in f.parts): at = f.relative_to(HERE.parent).as_posix(); name.update(at.encode() + b"\0" + f.read_bytes()); t.add(f, at)
    return out.getvalue(), name.hexdigest()[:10]


def main(a):
    if not a or a[0] in ("-h", "--help"): print(__doc__); return 2
    if a[0] == "run": run(a[1], a[2], None if a[3:4] in ([], ["-"]) else a[3], int(a[4]) if a[4:] else 12); return 0
    if a[0] == "write" and os.name != "nt": return 0 if write(int(a[1])) == int(a[1]) else 1
    if a[0] == "steps" and os.name != "nt": return 1 if steps(*a[1:3]) else 0
    if a[0] == "steps": way, only = harness_there(), os.environ.get("DEVDAY_ONLY", ""); return ssh(f"cd {THERE} && DEVDAY_ONLY={only} taskset -c {CPUS} {way} steps builds/{version_there(a[1], way)} {' '.join(a[2:])}").returncode
    if a[0] == "old": sys.stdout.buffer.write(old().encode()); return 0
    if a[0] == "again": again(a[1:]); return 0
    if a[0] == "renew" and os.name != "nt": renew(int(a[1]) if a[1:] else 4); return 0
    if a[0] == "page": d, was = (load(x) for x in (a[1], a[2] if a[2:] else a[1])); print(page(d, was if a[2:] else None)); return 0
    if a[0] == "judge": [print(x, Counter(y["result"] for y in judged(x)["rows"])) for x in a[1:]]; return 0
    if a[0] == "table": print(table([load(x) for x in a[1:]])); return 0
    if a[0] in ("fill", "take"): globals()[a[0]](a[1]); return 0
    if a[0] == "gate-here": relay.Gate(ROOT, MODEL, sys.stdin.readline().strip()).stay(); return 0
    if a[0] == "gate?": at = relay.there(ROOT / "gate.sock"); print(at); return 0 if at else 1
    if a[0] == "gate": gate_there(harness_there()); return 0
    if a[0] in ("write", "renew"): far(harness_there(), " ".join(a), f"{a[0]}-{time.strftime('%Y%m%d-%H%M%S')}"); return 0
    if a[0] == "baseline": baseline(a[1], a[2:]); return 0
    take_ = lambda w, other: a.pop(a.index(w) + 1) if w in a[:-1] else other
    people, last, name = int(take_("--quick", 12)), take_("--against", None), take_("--name", None); from_here(a[0], name, last, people)
    if people == 12 and "--keep" not in a:
        way = harness_there(); far(way, "renew 4", f"renew-{time.strftime('%Y%m%d-%H%M%S')}"); to = PAGES.parent / "old"; to.mkdir(parents=True, exist_ok=True)          # four new people for tomorrow, written after the page is there
        (to / "README.md").write_bytes(ssh(f"cd {THERE} && {way} old", capture_output=True).stdout); subprocess.run(["scp", "-q", f"{AIPC}:{THERE}/retired/*.json", str(to)])
    return 0


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
