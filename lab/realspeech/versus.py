"""Does one version of TerpPilot understand spoken requests better than another? Two branches, the same rows, one verdict.

    python lab/realspeech/versus.py my/branch                         against origin/next, every row that lab/realspeech_test.py knows
    python lab/realspeech/versus.py my/branch against v0.5.3 talk     against another version, and only this set
    python lab/realspeech/versus.py my/branch held /path/rows.jsonl   only the rows of this file from outside the repo. Of these it prints how many and of what kind, never the words:
                                                                      whoever improves TerpPilot must not have read them
    python lab/realspeech/versus.py my/branch file rows.jsonl         the same with the words, for rows that are no secret
    python lab/realspeech/versus.py board a/branch b/branch v0.5.3     many versions in one table, each against origin/next, and the rows that each of them newly gets wrong
    CHECK_AT_ONCE=3                                                   how many processes at a time. Without it 4

A version is a branch, a tag or a commit, or the folder of a checkout, for work that is not committed yet. Branches are laid out in a temporary folder and taken away afterwards.
The rows, the judge and the small Windows are the ones that lie beside this file, for both versions.

Exit code: 0 it does nothing wrong that the other one does not, 1 it does, 2 one of them could not run, and then there is no verdict.

The chance in the verdict is McNemar's exact test over the rows that only one of the two gets wrong: how often a gap this big comes up when both are equally good. It takes the rows
as if they had nothing to do with each other. Forty of them can have one and the same cause, so read the rows before you believe the number.
"""
import collections
import contextlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
WORDS = sys.argv[1:]
sys.argv[1:] = []                                   # realspeech_test reads them too
sys.path.insert(0, str(LAB))
import bench_sums
import realspeech_test as test

HOWS, BAD = (test.RIGHT, test.MODEL, test.WRONG, test.LOST), (test.WRONG, test.LOST)
PIECE = 1500                                        # rows for one process, so that none takes much longer than a minute


def stop(why):
    print(why)
    sys.exit(2)                                     # and not 1, which says that the first version is worse


def git(*words):
    return subprocess.run(["git", "-C", str(LAB.parent), *words], capture_output=True, encoding="utf-8")


@contextlib.contextmanager
def versions(names):
    """(a temporary folder, for each of these versions the folder where it lies)"""
    folder, laid, trees = Path(tempfile.mkdtemp(prefix="versus-")), [], []
    try:
        for i, rev in enumerate(names):
            at = Path(rev).resolve()
            if not (at / "lab" / "said_test.py").is_file():
                laid.append(at := folder / f"tree{i}")
                if (r := git("worktree", "add", "--detach", "--force", str(at), rev)).returncode:
                    stop(f"{rev}: {r.stderr.strip().splitlines()[-1]}")
            trees.append(at)
            print(f"{rev}: {subprocess.run(['git', '-C', str(at), 'log', '-1', '--format=%h %s'], capture_output=True, encoding='utf-8').stdout.strip()[:140]}", flush=True)
        yield folder, trees
    finally:
        for at in laid:
            git("worktree", "remove", "--force", "--force", str(at))
        shutil.rmtree(folder, ignore_errors=True)


def piece(tree, words, out):
    """Some of the rows for one version: what became of each, or why it could not run."""
    here = [] if os.name == "nt" else [str(LAB / "elsewhere.py")]
    r = subprocess.run([sys.executable, *here, str(LAB / "realspeech_test.py"), *words, "out", str(out)], cwd=LAB.parent, env={**os.environ, "REALSPEECH_TREE": str(tree)},
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
    if out.is_file():
        return json.loads(out.read_text("utf-8")), None
    ends = [x.strip() for x in r.stdout.splitlines() if re.match(r"\w[\w.]*(Error|Exception|Exit|Interrupt)\b", x)]
    return [], (ends or [f"exit {r.returncode}"])[-1]


def both(trees, sets, file, folder):
    """For each version (what became of every row, why it could not run)."""
    many, at_once = sum(1 for _ in test.rows(sets, file)), int(os.environ.get("CHECK_AT_ONCE") or 4)
    if not many:
        stop("There are no such rows.")
    pieces = max(1, math.ceil(many / PIECE), min(at_once // 2, many // 300))
    words = [*sets, *(["file", str(file)] if file else [])]
    with ThreadPoolExecutor(at_once) as pool:
        going = [[pool.submit(piece, tree, [*words, "part", f"{n + 1}/{pieces}"], folder / f"{i}-{n}.json") for n in range(pieces)] for i, tree in enumerate(trees)]
    out = []
    for version in going:
        came, why, rows = [x.result() for x in version], None, [None] * many
        for n, (some, trouble) in enumerate(came):
            why = why or trouble
            if not trouble:
                rows[n::pieces] = some
        out.append((rows, why))
    return out


def told(names, a, b, held=False):
    """Prints what differs. a, b: what became of the rows with the first and with the second version. Returns how many only the first gets wrong."""
    wide = max(map(len, names))
    print(f"\n{'':{wide}}" + "".join(f"{h:>8}" for h in HOWS) + f"{'of':>8}")
    for name, rows in zip(names, (a, b)):
        n = collections.Counter(r["how"] for r in rows)
        print(f"{name:{wide}}" + "".join(f"{n[h]:8}" for h in HOWS) + f"{len(rows):8}")
    bad_a, bad_b = ([r["how"] in BAD for r in rows] for rows in (a, b))
    pairs = list(zip(a, b, bad_a, bad_b))
    worse, better = [(x, y) for x, y, p, q in pairs if p and not q], [(x, y) for x, y, p, q in pairs if q and not p]
    for title, some in ((f"only {names[0]} gets wrong", worse), (f"only {names[1]} gets wrong", better)):
        print(f"\n{len(some)} rows {title}{':' * bool(some)}")
        if held:
            for kind, n in collections.Counter(x["kind"] or "no kind" for x, _ in some).most_common():
                print(f"  {n:5}  {kind}")
            continue
        for x, y in some:
            print(f"  {' / '.join(x['say'])}   [{x['set']}, {x['kind']}]", *(f"      {who:{wide}}  {r['how']}: {', '.join(r['did']) or 'nothing done'}{', and the model asked' * bool(r['told'])}" for who, r in zip(names, (x, y))), sep="\n")
    moved = collections.Counter((y["how"], x["how"]) for x, y, p, q in pairs if not p and not q and x["how"] != y["how"])
    print(f"\n{moved['model', 'right']} rows only {names[0]} does at once and the other gives to the model, {moved['right', 'model']} the other way round")
    chance = bench_sums.luck([not x for x in bad_a], [not x for x in bad_b])
    how = "no difference that is more than luck" if chance >= .05 else "better" if len(better) > len(worse) else "worse"
    print(f"\n{names[0]} against {names[1]}: {how} ({len(worse)} became wrong, {len(better)} became right" + (f"; luck alone does as much {100 * chance:.2g} times in 100)" if worse or better else ")"))
    return len(worse)


def board(names, other, sets, file, held):
    """Many versions, one after the other, each against the same one. That one is asked once."""
    table = []
    with versions([other]) as (folder, trees):
        [(base, why)] = both(trees, sets, file, folder)
    if why:
        stop(f"{other}: could not run: {why[:300]}")
    for name in names:
        with versions([name]) as (folder, trees):
            [(rows, why)] = both(trees, sets, file, folder)
        if why:
            print(f"    could not run, which says nothing about how well it does: {why.split(':')[0] if held else why[:200]}", flush=True)
            table.append((name, None))
            continue
        worse = [(x, y) for x, y in zip(rows, base) if x["how"] in BAD and y["how"] not in BAD]
        table.append((name, (collections.Counter(r["how"] for r in rows), len(worse), sum(y["how"] in BAD and x["how"] not in BAD for x, y in zip(rows, base)))))
        for x, _ in [] if held else worse:
            print(f"    newly wrong: {' / '.join(x['say'])}   {', '.join(x['did']) or 'nothing done'}", flush=True)
    n, wide = collections.Counter(r["how"] for r in base), max(map(len, [other, *names]))
    print(f"\n{'':{wide}}" + "".join(f"{h:>8}" for h in HOWS) + "   newly wrong   newly right")
    print(f"{other:{wide}}" + "".join(f"{n[h]:8}" for h in HOWS))
    for name, got in table:
        print(f"{name:{wide}}" + ("".join(f"{got[0][h]:8}" for h in HOWS) + f"{got[1]:14}{got[2]:14}" if got else "   could not run"))
    return 2 if any(not got for _, got in table) else int(any(got[1] for _, got in table))


def main():
    if not WORDS or WORDS[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    words = list(WORDS)
    take = lambda word: (words.pop(i + 1), words.pop(i))[0] if (i := words.index(word) if word in words[:-1] else 0) else None
    held, open_file, other = take("held"), take("file"), take("against") or "origin/next"
    file = Path(held or open_file).resolve() if held or open_file else None
    if words[0] == "board":
        return board(words[1:], other, [], file, held)
    names, sets = [words[0], other], words[1:]
    with versions(names) as (folder, trees):
        came = both(trees, sets, file, folder)
    for name, (_, why) in zip(names, came):
        if why:
            print(f"\n{name}: could not run, which says nothing about how well it does: {why.split(':')[0] if held else why[:300]}")          # an error may name the words it stumbled over
    if any(why for _, why in came):
        return 2
    return int(bool(told(names, *(rows for rows, _ in came), held=bool(held))))


if __name__ == "__main__":
    sys.exit(main())
