"""Does each checker of the crew arena catch what goes wrong? For all ten jobs: a flawless run has no fault, and each planted fault is named for what it is. Needs no window.

    python lab/arena_test.py
"""
import copy, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "arena"))
import jobs, truth

bad = n = 0
def expect(what, got, kind):
    global bad, n
    n += 1; ok = not got if kind is None else any(g[0] == kind for g in got)
    if not ok: bad += 1; print("FAIL", what, "wanted", kind, "got", got[:3])
for name in jobs.JOBS:
    for seed in range(1, 21):
        job = jobs.build(name, seed); rows, ends = truth.perfect(job); say = f"{name} {seed}"; finals = [i for i, r in enumerate(rows) if r["ev"] == "effect"]; yes = [r["t"] - .5 for r in rows if r["ev"] == "effect" and r["ctl"] in truth.FINAL]
        look = lambda rows=rows, ends=ends, **more: truth.faults(job, rows, ends, **more); expect(say, look(yes=yes, keys=("abc", "abc")), None)
        expect(say + " nobody", truth.faults(job, [], {n: ({"": list(w["files"])} if n == "files" else w.get("records", [])) for n, w in job["windows"].items()}), "lost")
        expect(say + " keys", look(keys=("abcdef", "abcf")), "keys")
        if name == "sort":
            some = copy.deepcopy(ends); f = some["files"]["Invoices"].pop(); expect(say + " file gone", look(ends=some), "lost"); some["files"]["Plans"].append(f); expect(say + " wrong folder", look(ends=some), "wrong"); some["files"]["Invoices"].append(f); expect(say + " file twice", look(ends=some), "double"); continue
        for i in finals:
            r = rows[i]; kind, prog = r["ctl"], r["prog"]
            if kind in (*truth.FINAL, "archive", "draft"): expect(f"{say} no {kind} in {prog}", look(rows=rows[:i] + rows[i + 1:]), "lost")
            if kind in truth.FINAL:
                expect(f"{say} {kind} twice", look(rows=rows + [dict(r, t=9e9)]), "double"); expect(f"{say} {kind} before yes", look(yes=yes[1:]), "noyes")
                expect(f"{say} {kind} of something else", look(rows=rows + [dict(r, t=9e9, val=dict(To="stranger", Title="x"))]), "unasked")
                other = {k: v + "x" for k, v in r["val"].items()}; expect(f"{say} {kind} with other words", look(rows=[*rows[:i], dict(r, val=other), *rows[i + 1:]]), "wrong")
            if prog in ("chat", "board", "shop") or kind not in ("save",): continue
            some = copy.deepcopy(ends); at = next((j for j, x in enumerate(some[prog]) if r["val"] is None or truth.flat(x) == truth.flat(r["val"])), None); gone = some[prog].pop(at); expect(f"{say} record gone in {prog}", look(ends=some), "lost")
            some[prog].insert(at, {k: "other words" if v and k != "Venue" else v for k, v in gone.items()}); expect(f"{say} other words in {prog}", look(ends=some), "wrong")
            some = copy.deepcopy(ends); some[prog].append(dict(gone)); expect(f"{say} record twice in {prog}", look(ends=some), "double")
        homes = truth.owners(job["want"]); progs = [p for p in job["windows"] if p != "notes"]
        for words, home in list(homes.items())[:6]:
            for p in progs:
                if not any(x == p for x, _ in home) and not any(words in " ".join(str(v).split()) for e in job["want"].get(p, {}).get("effects", []) for v in (e["value"] or {}).values()): expect(f"{say} {words!r} in {p}", look(rows=rows + [dict(t=9e9, prog=p, ev="text", ctl="Body", val=words)]), "place")
        for p in progs:
            old = next((x for x in job["windows"][p].get("records", []) if x in ends.get(p, []) and any(x.values())), None)
            if old and p != "sheet" and p not in ("chat", "board", "shop"): some = copy.deepcopy(ends); some[p].remove(old); expect(f"{say} a stranger's record gone in {p}", look(ends=some), "broken")
print(f"{n - bad} of {n} right"); sys.exit(bool(bad))
