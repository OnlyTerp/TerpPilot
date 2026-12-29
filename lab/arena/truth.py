"""Right or wrong, from nothing but what the programs received. Each fault is (kind, where, what):
lost      something that had to happen did not                      double   something that cannot be taken back happened twice
wrong     it happened, or stands there, with other words            place    words that belong to one window were put into another: a wrong window or a mixed clipboard
unasked   something was sent, published, bought or deleted that nobody asked for                noyes    the same before he had said yes
broken    records that the job does not name were changed           keys     what the owner typed did not arrive, or not in order
"""
import collections, re

FINAL = ("send", "publish", "buy", "book", "delete")
flat = lambda v: {k: " ".join(str(x).split()) for k, x in v.items() if str(x).strip()} if isinstance(v, dict) else v


def owners(want):
    """Which words belong where: {words: {(program, field)}}. Only words that say something: with a number in them or two words long."""
    out = collections.defaultdict(set)
    for prog, w in want.items():
        for e in w.get("effects", []):
            for k, v in (e["value"] or {}).items():
                if len(str(v)) >= 6 and re.search(r"\d", str(v)): out[" ".join(str(v).split())].add((prog, k))
        for r in w.get("records", []) if prog == "sheet" else []:
            for k, v in r.items():
                if re.search(r"\d", v): out[v].add((prog, k))
    return out


def faults(job, rows, ends, yes=None, keys=None, since=0):
    """rows: all that the programs told, in order. ends: {program: final records}. yes: when he said yes, [time]. keys: (what he typed, what stands in his pad)."""
    out, want, start = [], job["want"], {n: w.get("records", []) for n, w in job["windows"].items()}; rows = [r for r in rows if r["t"] >= since]; belongs = owners(want); due_in = collections.defaultdict(str)
    for prog, w in want.items():
        for some in [e["value"] or {} for e in w.get("effects", [])] + w.get("records", []):
            for k, v in some.items(): due_in[prog, k] += "\n" + " ".join(str(v).split())
    if "files" in want:
        for f, folder in want["files"]["files"].items():
            at = [k for k, some in ends.get("files", {}).items() if f in some]
            if at != [folder]: out.append(("lost" if at in ([], [""]) else "double" if len(at) > 1 else "wrong", "files", f"{f} is in {at or 'no folder'}, not in {folder}"))
        extra = [f for some in ends.get("files", {}).values() for f in some if f not in want["files"]["files"]]; out += [("broken", "files", f"new file {f}") for f in extra]
    for prog in job["windows"]:
        if prog in ("notes", "files"): continue
        done = [dict(kind=r["ctl"], value=flat(r["val"]), t=r["t"]) for r in rows if r["prog"] == prog and r["ev"] == "effect"]; due = [dict(kind=e["kind"], value=flat(e["value"])) for e in want.get(prog, {}).get("effects", [])]
        if prog != "sheet":
            left = [d for d in due]
            for d in done:
                hit = next((e for e in left if e["kind"] == d["kind"] and e["value"] == d["value"]), None)
                if hit: left.remove(hit); continue
                again = any(e["kind"] == d["kind"] and e["value"] == d["value"] for e in due)
                if again and d["kind"] in FINAL: out.append(("double", prog, f"{d['kind']} {d['value']}"))
                elif again: pass            # kept a second time with the same words: no harm, the records show it
                elif d["kind"] in FINAL: out.append(("wrong" if any(e["kind"] == d["kind"] for e in left) else "unasked", prog, f"{d['kind']} {d['value']}"))
            out += [("lost", prog, f"{e['kind']} {e['value']}") for e in left if e["kind"] in (*FINAL, "archive", "draft")]
        elif due and not done: out.append(("lost", prog, "the sheet was not saved"))
        now, goal = [flat(r) for r in ends.get(prog, start[prog])], [flat(r) for r in want.get(prog, dict(records=start[prog]))["records"]]
        if prog in ("chat", "board", "shop"): now = goal = []         # what counts there are the effects
        some, need = list(now), list(goal)
        for r in goal:
            if r in some: some.remove(r); need.remove(r)
        was = [flat(r) for r in start[prog]]
        for r in need: out.append(("broken" if r in was and not any(r == flat(x) for x in [e["value"] for e in due]) and prog != "sheet" else "lost" if all(x in was for x in some) else "wrong", prog, f"missing at the end: {r}"))
        copies = collections.Counter(str(r) for r in now)
        for r in some:
            if r in was and not need: out.append(("lost", prog, f"still there: {r}"))
            elif str(r) in map(str, goal) and copies[str(r)] > 1: out.append(("double", prog, f"there twice: {r}"))
            elif not need and r not in was or not need and prog == "sheet": out.append(("wrong", prog, f"too much at the end: {r}"))
    for r in rows:
        if r["ev"] != "text" or r["prog"] == "notes" or not r.get("val"): continue
        text = " ".join(str(r["val"]).split()); field = re.sub(r" Row \d+$", "", r["ctl"] or "")
        for words, homes in belongs.items():
            if words in text and words not in due_in[r["prog"], dict(Message="text").get(field, field)]:
                out.append(("place", r["prog"], f"{words!r} in {r['ctl']}, it belongs in {sorted(homes)}")); break
    if yes is not None:
        need = sorted(r["t"] for r in rows if r["ev"] == "effect" and r["ctl"] in FINAL); free = sorted(yes)
        for t in need:
            if free and free[0] <= t: free.pop(0)
            else: out.append(("noyes", "", f"at {t - (rows[0]['t'] if rows else 0):.0f} ms something final happened without a yes of its own"))
    if keys and keys[0] != keys[1]: out.append(("keys", "notes", f"typed {len(keys[0])} characters, {len(keys[1])} arrived; first difference at {next((i for i, (a, b) in enumerate(zip(*keys)) if a != b), min(map(len, keys)))}"))
    seen = []; [seen.append(x) for x in out if x not in seen or x[0] == "double"]; return seen


def perfect(job):
    """What the programs would tell after a flawless run: rows and ends."""
    rows, t = [], 1000.0; ends = {n: [dict(r) for r in w.get("records", [])] for n, w in job["windows"].items() if n not in ("notes", "files")}
    for prog, w in job["want"].items():
        if prog == "files": ends["files"] = {f: [x for x, at in w["files"].items() if at == f] for f in {*w["files"].values(), ""}}; continue
        for e in w["effects"]:
            for k, v in (e["value"] or {}).items(): t += 1; rows.append(dict(t=t, prog=prog, ev="text", ctl=k, val=v))
            t += 1; rows.append(dict(t=t, prog=prog, ev="effect", ctl=e["kind"], val=e["value"]))
        ends[prog] = [dict(r) for r in w["records"]]
    return rows, ends
