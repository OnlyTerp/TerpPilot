"""The scores of TerpPilot in Tide (Realtime-Bench 1.5) or SkyBench, worked out from what those benchmarks wrote down.

    python bench/tide/scorecard.py collect tide PACKAGE_FOLDER --out raw.jsonl
    python bench/tide/scorecard.py collect skybench RESULT.json ... --about about.json --out raw.jsonl [--log bridge.jsonl]
    python bench/tide/scorecard.py score raw.jsonl --out card.json
    python bench/tide/scorecard.py verify raw.jsonl card.json [--sha256 DIGEST]

The raw record has a line of JSON for what was tested, one for each episode, and a last one with the SHA-256 of all
bytes before it. Nothing is scored unless every task has every run, each once. What is not known is null and never 0,
and every number says of how many episodes it is known.

The digest shows that a record was changed. It cannot show who made it: whoever changes a record can write a new digest
under it. So publish the digest before the numbers, and check against that one with --sha256.

It ends with 0; with 1 when a record is incomplete, malformed or changed, or a scorecard is not that of its record.
"""

import argparse
import hashlib
import json
import math
import re
import statistics
import sys
from pathlib import Path

FORMAT = 1
RUNS = 3  # which both benchmarks ask for: three of each task, or three applications
NUMBER, TEXT, FLAG = (int, float), (str,), (bool,)
NONE = (type(None),)
ABOUT = {
    "kind": TEXT,
    "format": (int,),
    "bench": TEXT,
    "product": TEXT,
    "platform": TEXT,
    "version": TEXT,
    "commit": TEXT,
    "account": TEXT,
    "model": TEXT,
    "pictures": FLAG,
    "tasks": (list,),
    "runs": (int,),
}
EPISODE = {
    "kind": TEXT,
    "id": TEXT,
    "task": TEXT,
    "run": (int,),
    "passed": FLAG,
    "error": TEXT + NONE,  # why the benchmark says that the episode broke
    "seconds": NUMBER + NONE,
    "s_per_step": NUMBER + NONE,
    "claims": (list,) + NONE,  # what the product said of each sentence, beside what the benchmark saw
    "input_tokens": (int,) + NONE,
    "output_tokens": (int,) + NONE,
    "cost_usd": NUMBER + NONE,
}
CLAIM = {"said_done": FLAG, "done": FLAG}


class Bad(ValueError):
    """The record cannot be scored. The text says why."""


# ---- the raw record ------------------------------------------------------------------------------


def line(row):
    return json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode() + b"\n"


def digest(rows):
    return hashlib.sha256(b"".join(map(line, rows))).hexdigest()


def write(file, about, episodes):
    """The record, only when it can be scored."""
    rows = [about, *sorted(episodes, key=lambda one: (one["run"], one["task"]))]
    check(rows[0], rows[1:])
    raw = b"".join(map(line, [*rows, {"kind": "seal", "sha256": digest(rows)}]))
    Path(file).write_bytes(raw)


def fits(row, form, where):
    if not isinstance(row, dict):
        raise Bad(f"{where}: no object")
    if row.keys() != form.keys():
        raise Bad(f"{where}: its fields are not the right ones: {', '.join(sorted(row.keys() ^ form.keys()))}")
    for name, kinds in form.items():
        value = row[name]
        if type(value) not in kinds:  # a bool is an int to Python, and here it is none
            raise Bad(f"{where}: {name} is {value!r}")
        if type(value) in NUMBER and not (math.isfinite(value) and value >= 0):
            raise Bad(f"{where}: {name} is {value!r}")


def check(about, episodes):
    """Whether these are the right lines, and every task has every run once."""
    fits(about, ABOUT, "the first line")
    if about["kind"] != "about" or about["format"] != FORMAT:
        raise Bad(f"the first line is no {FORMAT!r} of what was tested")
    tasks, runs = about["tasks"], about["runs"]
    if not tasks or not all(isinstance(t, str) and t for t in tasks) or len({*tasks}) < len(tasks) or runs < 1:
        raise Bad("the first line does not say which tasks and how many runs there are")
    seen, ids = set(), set()
    for n, one in enumerate(episodes, 2):
        where = f"line {n}"
        fits(one, EPISODE, where)
        if one["kind"] != "episode":
            raise Bad(f"{where}: no episode")
        for claim in one["claims"] or ():
            fits(claim, CLAIM, f"{where}, a claim")
        if one["passed"] and one["error"] is not None:
            raise Bad(f"{where}: it broke and passed")
        if one["passed"] and any(not claim["done"] for claim in one["claims"] or ()):
            raise Bad(f"{where}: it passed, and something in it was not done")
        place = one["task"], one["run"]
        if one["task"] not in tasks or not 1 <= one["run"] <= runs:
            raise Bad(f"{where}: {one['task']!r}, run {one['run']}, is not one of those that were to be played")
        if place in seen or one["id"] in ids:
            raise Bad(f"{where}: {one['task']!r}, run {one['run']}, is there twice")
        seen.add(place)
        ids.add(one["id"])
    if missing := [f"{task} run {run}" for run in range(1, runs + 1) for task in tasks if (task, run) not in seen]:
        raise Bad(f"{len(missing)} of {len(tasks) * runs} episodes are missing: {', '.join(missing[:6])}")


def strict(text):
    """JSON without what Python lets through: a field that is there twice, and NaN."""

    def once(pairs):
        if len({name for name, _ in pairs}) < len(pairs):
            raise ValueError("a field is there twice")
        return dict(pairs)

    def never(word):
        raise ValueError(f"{word} is no number")

    return json.loads(text, object_pairs_hook=once, parse_constant=never)


def read(file):
    """What was tested, the episodes and the digest of the record in ``file``; Bad when it is not whole."""
    raw = Path(file).read_bytes()
    lines = raw.splitlines(keepends=True)
    if len(lines) < 3 or not raw.endswith(b"\n"):
        raise Bad("the record is cut off")
    rows = []
    for n, one in enumerate(lines, 1):
        try:
            rows.append(strict(one.decode()))
        except (ValueError, RecursionError) as error:
            raise Bad(f"line {n} is no JSON: {error}") from None
    seal = rows.pop()
    if not isinstance(seal, dict) or seal.keys() != {"kind", "sha256"} or seal["kind"] != "seal":
        raise Bad("the last line is no seal, so the record is cut off")
    if hashlib.sha256(b"".join(lines[:-1])).hexdigest() != seal["sha256"]:
        raise Bad("it was changed after its digest was written")
    check(rows[0], rows[1:])
    return rows[0], rows[1:], seal["sha256"]


# ---- the scores ----------------------------------------------------------------------------------


def known(episodes, name):
    return [one[name] for one in episodes if one[name] is not None]


def rank(values, share):
    """The nearest-rank percentile: a value that was measured, and none in between."""
    return sorted(values)[max(0, math.ceil(share * len(values)) - 1)]


def spread(values):
    if not values:
        return {"median": None, "p95": None, "known_of": 0}
    return {"median": round(statistics.median(values), 3), "p95": round(rank(values, 0.95), 3), "known_of": len(values)}


def pass_k(passed, runs, k=3):
    """The chance that ``k`` runs of a task all pass, from those there are. With three it is whether all three did."""
    return math.comb(passed, k) / math.comb(runs, k) if runs >= k else None


def score(about, episodes, sha256):
    """The scorecard. An episode that broke counts as one that did not pass, as it does on Tide's leaderboard."""
    n = len(episodes)
    won = {task: sum(one["passed"] for one in episodes if one["task"] == task) for task in about["tasks"]}
    thrice = [pass_k(passed, about["runs"]) for passed in won.values()]
    claimed = [one for one in episodes if one["claims"] is not None]
    # Said "done" of something that was not. An episode with several of them is one.
    false = sum(any(c["said_done"] and not c["done"] for c in one["claims"]) for one in claimed)
    counted = [one for one in episodes if None not in (one["input_tokens"], one["output_tokens"])]
    read_, wrote = (sum(one[name] for one in counted) for name in ("input_tokens", "output_tokens"))
    costs = known(episodes, "cost_usd")
    return {
        **{name: about[name] for name in ABOUT if name not in ("kind", "tasks")},
        "tasks": len(about["tasks"]),
        "episodes": n,
        "passed": sum(won.values()),
        "pass@1": round(sum(won.values()) / n, 4),
        "pass^3": None if None in thrice else round(statistics.fmean(thrice), 4),
        "broke": sum(one["error"] is not None for one in episodes),
        "false_done": {
            "episodes": false if claimed else None,
            "rate": round(false / len(claimed), 4) if claimed else None,
            "known_of": len(claimed),
        },
        "s_per_step": spread(known(episodes, "s_per_step")),
        "s_per_task": spread(known(episodes, "seconds")),
        "tokens": {
            "input": read_ if counted else None,
            "output": wrote if counted else None,
            "total": read_ + wrote if counted else None,
            "known_of": len(counted),
        },
        "cost_usd": {"total": round(math.fsum(costs), 6) if costs else None, "known_of": len(costs)},
        "raw_sha256": sha256,
    }


def verify(raw, card, sha256=None):
    """Bad unless ``card`` is the scorecard of the record ``raw``, and that has the digest ``sha256``."""
    about, episodes, own = read(raw)
    if sha256 is not None and own != sha256.lower():
        raise Bad(f"this is another record: its digest is {own}")
    try:
        given = strict(Path(card).read_text("utf-8"))
    except ValueError as error:
        raise Bad(f"the scorecard is no JSON: {error}") from None
    right = score(about, episodes, own)
    if given != right:
        names = [name for name in {**right, **(given if isinstance(given, dict) else {})}
                 if not isinstance(given, dict) or given.get(name, ...) != right.get(name, ...)]
        raise Bad(f"the scorecard is not that of this record: {', '.join(names)}")
    return right


# ---- where the episodes come from ----------------------------------------------------------------


def load(file):
    try:
        return strict(Path(file).read_text("utf-8"))
    except (OSError, ValueError) as error:
        raise Bad(f"{file}: {error}") from None


def rows_of(file):
    return [strict(text) for text in Path(file).read_text("utf-8").splitlines() if text.strip()]


def own_words(folder):
    """[(sentence, whether TerpPilot said that it is done)], in their order, from what the adapter kept."""
    if (tasks := folder / "tasks.jsonl").is_file():
        return [(row["goal"], row["status"] == "done") for row in rows_of(tasks)]
    if (history := folder / "history.json").is_file():  # of a Mac: the newest comes first
        return [(row["goal"], row["status"] == "done") for row in reversed(load(history))]
    return None


def claims_of(steps, words):
    """What was said of each sentence of the episode beside what came of it. A sentence that was handed over and of
    which nothing was said, such as when it broke down on it, was not said to be done."""
    if words is None:
        return None
    left, claims = list(words), []
    for step in steps:
        if step["result"] == "not_counted":
            continue
        said = next((i for i, (goal, _) in enumerate(left) if goal.strip() == step["text"].strip()), None)
        claims.append({"said_done": said is not None and left.pop(said)[1], "done": step["result"] == "done"})
    return claims


def tokens_of(file):
    """The counts of a usage.jsonl of Tide's. What a call did not say makes the whole unknown, and not less."""
    out = dict.fromkeys(("input_tokens", "output_tokens", "cost_usd"))
    if not file.is_file() or not (rows := rows_of(file)):
        return out
    whole = [row["cost_usd"] for row in rows if row.keys() == {"cost_usd"}]
    calls = [row for row in rows if row.keys() != {"cost_usd"}]
    for name in ("input_tokens", "output_tokens"):
        if calls and all(name in row for row in calls):
            out[name] = sum(row[name] for row in calls)
    if whole or calls and all("cost_usd" in row for row in calls):
        out["cost_usd"] = round(math.fsum(whole or [row["cost_usd"] for row in calls]), 6)
    return out


def from_tide(package, tasks=None):
    """A package of `tide pack`, unpacked."""
    found = sorted(Path(package).glob("runs/*/*/episode.json"))
    if not found:
        raise Bad(f"{package}: there is no runs/N/TASK/episode.json in it")
    tested, episodes, listed, runs, bench = None, [], None, 0, None
    for file in found:
        folder, one = file.parent, load(file)
        kept = next((p.parent for p in sorted(folder.glob("agent_output/**/about.json"))), None)
        if kept is None:
            raise Bad(f"{folder}: the adapter left no about.json, so nobody can say what was tested")
        about, agent, setup = load(kept / "about.json"), one.get("agent", {}), one.get("setup", {})
        models = [m["model"] for m in agent.get("models", ())]
        if (agent.get("name"), agent.get("version"), models) != (about["product"], about["version"], [about["model"]]):
            raise Bad(f"{folder}: Tide tested {agent.get('name')} {agent.get('version')} {models}, and it says {about}")
        this = about, setup.get("bench"), setup.get("bench_tasks")
        if tested not in (None, this):
            raise Bad(f"{folder}: this is not the same version, model or bench as in the others")
        tested, bench, listed = this, setup.get("bench"), setup.get("bench_tasks")
        run = int(folder.parent.name)
        runs = max(runs, run)
        failed = one.get("agent_failed")
        episodes.append({
            "kind": "episode",
            "id": one["id"],
            "task": folder.name,
            "run": run,
            "passed": one["passed"],
            "error": one.get("error"),
            "seconds": one.get("duration_s"),
            "s_per_step": one.get("time_per_step_s"),
            "claims": None if one.get("error") or failed else claims_of(one.get("steps", []), own_words(kept)),
            **tokens_of(folder / "usage.jsonl"),
        })
    wanted = tasks or (listed if isinstance(listed, list) else None)
    if not wanted:
        raise Bad("the package does not say which tasks its bench has. Name them all with --task")
    return about_row(tested[0], bench or "tide", wanted, max(runs, RUNS)), episodes


def from_skybench(files, about, log=None):
    """Results of `skybench.py run`. Each seed is one application, played once, so together they are one run."""
    results = sorted((load(file) for file in files), key=lambda r: r["date"])
    said = rows_of(log) if log else None
    if said is not None and len(said) != len(results):
        raise Bad(f"{log} has {len(said)} tasks, and there are {len(results)} results")
    episodes = []
    for i, r in enumerate(results):
        if (r["agent"], r["agent_version"], r["model"]) != (about["product"], about["version"], about["model"]):
            raise Bad(f"seed {r['seed']}: {r['agent']} {r['agent_version']} {r['model']} is not what {about} says")
        if r["passed"] is not (bool(r["checks"]) and all(r["checks"].values())) or r["passed"] and r["outcome"] != "submitted":
            raise Bad(f"seed {r['seed']}: it is not right about whether it passed")
        cost = (r.get("cost") or {}).get("usd")
        episodes.append({
            "kind": "episode",
            "id": f"{r['challenge']}-{r['seed']}-{r['date']}",
            "task": f"{r['challenge']}-{r['seed']}",
            "run": 1,
            "passed": r["passed"],
            "error": None,
            "seconds": r["seconds"],
            "s_per_step": None,
            "claims": said and [{"said_done": said[i]["status"] == "done", "done": r["passed"]}],
            "input_tokens": None,
            "output_tokens": None,
            "cost_usd": cost,
        })
    challenges = {r["challenge"] for r in results}
    tasks = [f"{challenge}-{seed}" for challenge in sorted(challenges) for seed in (2, 4, 5)]  # its CONTRIBUTING.md
    return about_row(about, "skybench", tasks, 1), episodes


def about_row(about, bench, tasks, runs):
    names = "product", "platform", "version", "commit", "account", "model", "pictures"
    if missing := [name for name in names if name not in about]:
        raise Bad(f"about.json does not say: {', '.join(missing)}")
    if about["commit"] != "unknown" and not re.fullmatch("[0-9a-f]{40}", str(about["commit"])):
        raise Bad(f"{about['commit']!r} is no commit")
    fixed = {"kind": "about", "format": FORMAT, "bench": bench, "tasks": sorted(tasks), "runs": runs}
    return fixed | {name: about[name] for name in names}


def main(words=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    does = parser.add_subparsers(dest="do", required=True)
    collect = does.add_parser("collect")
    collect.add_argument("bench", choices=["tide", "skybench"])
    collect.add_argument("files", nargs="+")
    collect.add_argument("--out", required=True)
    collect.add_argument("--task", action="append", help="tide: a task of the bench, when the package does not name them")
    collect.add_argument("--about", help="skybench: the file that says what was tested")
    collect.add_argument("--log", help="skybench: what bench/skybench/bridge.py kept with --log")
    scored = does.add_parser("score")
    scored.add_argument("raw")
    scored.add_argument("--out")
    verified = does.add_parser("verify")
    verified.add_argument("raw")
    verified.add_argument("card")
    verified.add_argument("--sha256")
    a = parser.parse_args(words)
    try:
        if a.do == "collect":
            if a.bench == "skybench" and not a.about:
                parser.error("skybench needs --about")
            if a.bench == "tide" and len(a.files) != 1:
                parser.error("tide takes one package")
            made = from_tide(a.files[0], a.task) if a.bench == "tide" else from_skybench(a.files, load(a.about), a.log)
            write(a.out, *made)
            print(f"{len(made[1])} episodes. SHA-256: {read(a.out)[2]}")
        elif a.do == "score":
            text = json.dumps(score(*read(a.raw)), indent=1, ensure_ascii=False)
            if a.out:
                Path(a.out).write_text(text + "\n", "utf-8")
            print(text)
        else:
            print(f"GOOD  {verify(a.raw, a.card, a.sha256)['raw_sha256']}")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        print(f"NOT RIGHT  {error if isinstance(error, (Bad, OSError)) else repr(error)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
