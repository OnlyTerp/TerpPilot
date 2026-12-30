"""Which things have to come together for a request to end wrong? Puts slips of the model, quirks of the program and words said meanwhile together, more and more of them, and names the smallest sets that do it.

    python lab/yard/hunt.py my/branch                  seed 1, five minutes
    python lab/yard/hunt.py my/branch seed 7 many 60   other worlds, and 60 sets of two and of three

First each thing alone, in four worlds. What ends wrong alone is a cause, and is left out from then on. Then two and three of those that do no harm alone: when these end wrong, the harm is in
how they come together, which nobody looks for when each has a test of its own. Every set that ended wrong is said again in four other worlds, so a single stroke of bad luck is not a cause.
"""
import itertools
import random
import sys

WORDS = sys.argv[1:]
sys.argv[1:] = []
from pathlib import Path          # noqa: E402

sys.path[:0] = [str(Path(__file__).resolve().parents[1])]
from yard import score, worlds          # noqa: E402

THINGS = [("slip", x) for x in worlds.SLIPS] + [("quirk", x) for x in worlds.QUIRKS] + [("then", x) for x in worlds.THENS]


def made(things, seeds, times):
    """So many worlds with just these in them."""
    return list(itertools.islice(filter(None, (worlds.world(n, **dict(things)) for n in seeds)), times))


def main():
    words = list(WORDS)
    if not words or words[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    take = lambda word, other: int((words.pop(i + 1), words.pop(i))[0]) if (i := words.index(word) if word in words[:-1] else 0) else other
    seed, many = take("seed", 1), take("many", 40)
    rng, causes = random.Random(f"hunt {seed}"), []
    seeds = lambda: itertools.count(rng.randrange(1000, 10 ** 6))

    def tried(sets, times):
        """[(set, its worlds that ended wrong, how many it had)]"""
        todo = [(s, w) for s in sets for w in made(s, seeds(), times)]
        [(rows, why)] = score.run(trees, [w for _, w in todo], folder / str(len(list(folder.iterdir()))))
        if why:
            raise SystemExit(f"could not run: {why}")
        return [(s, [r for (t, _), r in zip(todo, rows) if t == s and r["how"] in score.BAD], sum(t == s for t, _ in todo)) for s in sets]

    with score.versus.versions(words[:1]) as (folder, trees):
        real = score.run
        score.run = lambda trees, todo, at: (at.mkdir(), real(trees, todo, at))[1]
        for size in (1, 2, 3):
            sets = [s for s in itertools.combinations(THINGS, size) if len({k for k, _ in s}) == size and not any(set(c) <= set(s) for c, *_ in causes)]
            if size > 1:
                sets = rng.sample(sets, min(many, len(sets)))
            sets = [s for s in sets if made(s, range(1, 30), 1)]
            found = [s for s, bad, _ in tried(sets, 4 if size == 1 else 2) if bad]
            for s, bad, of in tried(found, 4) if found else ():
                if len(bad) * 2 >= of:
                    causes.append((s, bad, of))
            print(f"{size} at a time: {len(sets)} sets, {sum(len(s) == size for s, *_ in causes)} of them end wrong by themselves", flush=True)
    for s, bad, of in causes:
        w = bad[0]["world"]
        print(f"\n{' + '.join(x for _, x in s)}: {len(bad)} of {of} worlds   {bad[0]['how']}\n    {w['say'][0]!r}" + (f", then {w['then']['say']!r}" if w.get("then") else "") + f"\n    told {bad[0]['heard']!r}")
    return int(bool(causes))


if __name__ == "__main__":
    sys.exit(main())
