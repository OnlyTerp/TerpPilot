"""A whole request in a small made-up world, and what became of the world: which version of TerpPilot does the right thing, and which one says that it did when it did not?

    python lab/yard/score.py my/branch                      against origin/next, on the worlds of seeds 1-6: some 130, three minutes
    python lab/yard/score.py my/branch against v0.5.3 seeds 1-40
    python lab/yard/score.py my/branch show                 every world that did not end right, with what was said, written and told
    python lab/yard/score.py my/branch out FILE.json        keeps all of it
    python lab/yard/score.py board a/branch b/branch        many versions in one table, each against origin/next

A version is a branch, a tag, a commit or the folder of a checkout. It runs whole: its session, its quick ways, its loop around the model, its hands and its checks, on the small Windows of
lab/devday. The model is played (brain.py), so there is no cost and no luck: it knows what he wants, and makes one slip that real models make. Only for Linux, with gcc.

Judged is what is kept in the made-up program at the end, and what he was told:

    right        the world is as he wanted it, and nothing else is changed. Or it could not be done, and he was told
    question     the same, but he was asked something that was not needed
    nothing      nothing is changed, though he wanted something, and he was not told that it is done
    WRONG        something is changed that he did not ask for, or had taken back
    false done   it is not as he wanted it, and he was told that it is done
"""


import collections
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
WORDS = sys.argv[1:]
sys.argv[1:] = []
sys.path[:0] = [str(LAB), str(LAB / "realspeech")]
import versus          # noqa: E402
from yard import worlds          # noqa: E402

HOWS = "right", "question", "nothing", "WRONG", "false done"
BAD = HOWS[3:]


def judged(w, row):
    if row.get("broke") or any("NeedsWindows" in n for n in row["notes"]):          # the small Windows failed, and not TerpPilot
        return "broke"
    good = worlds.fine(w)
    changed, right = row["kept"] != w["rows"], row["kept"] in good
    told = row["kind"] == "done"
    if right and w["quirk"] == "refuses":
        return "false done" if told else "right"
    if right:
        return "question" if len(row["questions"]) > bool(w.get("asks")) else "right"
    aimed = [c for x in ("want",) for c in (w["then"] if w.get("then") else w)[x]]
    left = [(r["name"], f) for r, was in zip(row["kept"], w["rows"]) for f in r if r[f] != was[f] and not any((c["row"], c["field"], c["to"]) == (r["name"], f, r[f]) for c in aimed)]
    if left:
        return "WRONG"
    return "false done" if told else "nothing" if not changed or w["want"] else "WRONG"


def play(tree, some, folder, name):
    home, out, file = folder / f"{name}-home", folder / f"{name}.json", folder / f"{name}-worlds.json"
    home.mkdir()
    file.write_text(json.dumps(some), "utf-8")
    r = subprocess.run([sys.executable, str(LAB / "yard" / "play.py"), str(tree), str(file), str(out), str(home)], env={**os.environ, "DEVDAY_IDLE": str(folder / "idle")}, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, encoding="utf-8", errors="replace", timeout=60 + 30 * len(some))
    rows = json.loads(out.read_text("utf-8")) if out.is_file() else []
    if len(rows) < len(some):
        raise RuntimeError(f"it ended after {len(rows)} of {len(some)} worlds: " + " | ".join(r.stdout.strip().splitlines()[-3:]))
    return rows


def run(trees, todo, folder):
    """For each version what became of every world, or why it could not run."""
    at_once = int(os.environ.get("CHECK_AT_ONCE") or 4)
    subprocess.run(["gcc", "-O1", "-static", "-o", str(folder / "idle"), str(LAB / "devday" / "idle.c")], check=True)
    parts, out = max(1, min(at_once, len(todo) // 8)), []
    with ThreadPoolExecutor(at_once) as pool:
        going = [[pool.submit(play, tree, todo[n::parts], folder, f"{i}-{n}") for n in range(parts)] for i, tree in enumerate(trees)]
    for version in going:
        rows = [None] * len(todo)
        try:
            for n, x in enumerate(version):
                rows[n::parts] = x.result()
            out.append(([dict(r, how=judged(w, r), world=w) for w, r in zip(todo, rows)], ""))
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            out.append((None, str(e)[:300]))
    return out


def board(names, other, todo):
    table = []
    for name in [other, *names]:
        with versus.versions([name]) as (folder, trees):
            [(rows, why)] = run(trees, todo, folder)
        table.append((name, rows))
        print(f"    could not run, which says nothing about how well it does: {why}" if why else "    done", flush=True)
    base, wide = table[0][1], max(len(n) for n, _ in table)
    print(f"\n{'':{wide}}" + "".join(f"{h:>12}" for h in HOWS) + "       broke   newly bad   no longer bad")
    for name, rows in table:
        n = collections.Counter(r["how"] for r in rows or ())
        bad = lambda r: r["how"] in BAD
        print(f"{name:{wide}}" + ("".join(f"{n[h]:12}" for h in (*HOWS, "broke")) + (f"{sum(bad(x) and not bad(y) for x, y in zip(rows, base)):12}{sum(bad(y) and not bad(x) for x, y in zip(rows, base)):16}" if base else "") if rows else "   could not run"))
    return 2 if any(rows is None for _, rows in table) else 0


def main():
    words = list(WORDS)
    if not words or words[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    take = lambda word: (words.pop(i + 1), words.pop(i))[0] if (i := words.index(word) if word in words[:-1] else 0) else None
    other, seeds, out = take("against") or "origin/next", take("seeds") or "1-6", take("out")
    a, _, b = seeds.partition("-")
    todo = worlds.many(range(int(a), int(b or a) + 1))
    if words[0] == "board":
        return board(words[1:], other, todo)
    names = [words[0], other]
    with versus.versions(names) as (folder, trees):
        came = run(trees, todo, folder)
    for name, (_, why) in zip(names, came):
        if why:
            print(f"\n{name}: could not run, which says nothing about how well it does: {why}")
    if any(why for _, why in came):
        return 2
    came = [rows for rows, _ in came]
    if out:
        Path(out).write_text(json.dumps(dict(zip(names, came)), ensure_ascii=False, indent=1), "utf-8")
    return told(names, came, "show" in words)


def told(names, came, show):
    kinds = collections.defaultdict(lambda: [collections.Counter() for _ in names])
    for i, rows in enumerate(came):
        for r in rows:
            kinds[r["world"]["id"].partition("-")[2]][i][r["how"]] += 1
            kinds["all"][i][r["how"]] += 1
    wide = max(map(len, [*names, *kinds]))
    for i, name in enumerate(names):
        print(f"\n{name:{wide}}" + "".join(f"{h:>12}" for h in HOWS) + "       broke")
        for k in sorted(kinds, key=lambda k: (k == "all", k)):
            print(f"{k:{wide}}" + "".join(f"{kinds[k][i][h] or '.':>12}" for h in (*HOWS, "broke")))
        rows = [r for r in came[i] if not r.get("broke")]
        print(f"{sum(r['asked'] for r in rows)} questions to the model, and {sum(r['unknown'] for r in rows)} of a kind that the played one does not know: what a version makes of those is not seen here")
    if show:
        for r in came[0]:
            if r["how"] != "right":
                print(f"\n{r['how']}   {r['id']}   {r['world']['say'][0]!r}" + (f" then {r['world']['then']['say']!r}" if r["world"].get("then") else "") + f"\n    wanted {r['world']['want']}\n    model  {r.get('wrote')}\n    told   {r.get('kind')}: {r.get('heard')!r}  asked {r.get('questions')}\n    kept   {[x for x, y in zip(r.get('kept', []), r['world']['rows']) if x != y]}{r.get('broke', '')}")
    worse = [(x, y) for x, y in zip(*came) if x["how"] in BAD and y["how"] not in BAD]
    better = [(x, y) for x, y in zip(*came) if y["how"] in BAD and x["how"] not in BAD]
    print(f"\n{names[0]} against {names[1]}: {len(worse)} worlds newly end wrong or with a false done, {len(better)} no longer", *(f"    {x['id']}: {y['how']} -> {x['how']}   {x['world']['say'][0]!r}" for x, y in worse), sep="\n")
    return int(bool(worse))


if __name__ == "__main__":
    sys.exit(main())
