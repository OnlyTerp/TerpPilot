"""How the unmerged branches of a repository fit together, worked out with git alone. It touches no branch and no file of the project, and pushes nothing.

    python mergemap.py                       fetch, then map every branch that is not in origin/next
    python mergemap.py --no-fetch            the same with what is here already
    python mergemap.py --auto                against the newest commit that a quarter of today's branches are built on. Best while the collecting branch is ahead of origin/next
    python mergemap.py --base origin/main    against another branch
    python mergemap.py --out FOLDER          where the map goes (default: a folder of its own among the temporary ones)
    python mergemap.py --days 3              leave out branches whose last commit is older than that
    python mergemap.py --skip NAME ...       leave these out: patterns such as codex/* work
    python mergemap.py --build BRANCH        also make a local branch with everything that goes in, a merge commit for each
    python mergemap.py --joints              also read the code of every two together, and name calls that only break once both are in. A few minutes more
    python mergemap.py --who src/pilot.py "refund card" ...    before you begin something: which branches touch these files, or have these words in what they add or say

It needs Python 3.11 and git 2.41 or newer, runs on Windows, Linux and Mac, and takes about a minute for a hundred branches.

What comes of it: map.json (everything, with the commit of each branch that was looked at) and map.md (the same to read):

    in it already   merging it would change nothing: its work is in the base under other commits
    inside others   its last commit is part of another branch, so that one brings it along
    fits            it merges into the base without a clash
    clashes         it does not, and in which files
    pairs           two that each fit the base and not each other
    names           two that bring in the same new name in one file for different things. git joins them without a word, and the program breaks
    broken together with --joints: two that git joins without a word, and one calls what the other one took away or changed (joints.py beside this file says how that is told)
    crowded         files that most branches change at once: one more there only makes more clashes
    alike           two that add many of the same lines, or the same new file: perhaps one job done twice
    order           one after another, the least entangled first, each one merged on top of those before it

That git can merge says nothing about whether the program still works. Run the tests on what --build makes.
"""
import argparse, datetime, difflib, fnmatch, json, os, re, subprocess, sys, tempfile
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

UNION = ["CHANGELOG.md", "lab/check.py"]          # lists that every branch adds a line to: both lines are kept. Look at what came of it, see lists() below
SETUP = []
WHO = "merge map <map@localhost> 0 +0000"


def git(*words, feed=None):
    p = subprocess.run(["git", *SETUP, *words], capture_output=True, input=feed.encode() if feed is not None else None)
    if p.returncode: raise SystemExit(f"git {' '.join(words)[:200]}: {p.stderr.decode('utf-8', 'replace').strip()[:600]}")
    return p.stdout.decode("utf-8", "replace")


def out(*words, **more): return git(*words, **more).strip()


def trials(pairs):
    """Merge two commits for each pair, without touching a file: (the tree, the files that clash, what git says about them). One git does them all, because starting one for each is what takes the time."""
    if not pairs: return []
    p = subprocess.run(["git", *SETUP, "merge-tree", "--write-tree", "--stdin", "--name-only", "-z", "--messages"], capture_output=True, input="".join(f"{x} {y}\n" for x, y in pairs).encode())
    words, came = iter(p.stdout.decode("utf-8", "replace").split("\0")), []
    for _ in pairs:
        clean = next(words, "").strip()
        if clean not in ("0", "1"): raise SystemExit(f"git merge-tree: {p.stderr.decode('utf-8', 'replace').strip()[:600] or 'it said something else than expected'}")
        tree, files, told = next(words), [], []
        while x := next(words): files.append(x)
        while n := next(words):
            for _ in range(int(n)): next(words)
            kind, says = next(words), next(words)
            if kind.startswith("CONFLICT"): told.append(says.strip())
        came.append((tree, [] if clean == "1" else sorted(set(files)), told))
    return came


def commits(rows):
    """Commits that no branch points at, for (tree, parents), so that a later merge knows what is in them."""
    with tempfile.TemporaryDirectory() as folder:
        names = []
        for i, (tree, *parents) in enumerate(rows):
            names.append(Path(folder, str(i)).as_posix()); Path(names[-1]).write_bytes("".join([f"tree {tree}\n", *(f"parent {p}\n" for p in parents), f"author {WHO}\ncommitter {WHO}\n\ntrial\n"]).encode())
        return out("hash-object", "-t", "commit", "-w", "--no-filters", "--stdin-paths", feed="\n".join(names) + "\n").splitlines() if names else []


def adds(text):
    """The lines that a patch adds, by file, without the ones too short to tell anything."""
    lines, at = defaultdict(set), None
    for x in text.splitlines():
        if x.startswith("+++ "): at = x[6:] if x[4:6] == "b/" else None
        elif at and x.startswith("+") and len(s := x[1:].strip()) > 24: lines[at].add(s)
    return lines


NAMES = re.compile(r"\bself\.([a-z_]\w{2,})(?=[^=()]*=(?!=))|^(?:async )?def (\w+)|^([A-Z_]{3,}) *=")


def names(tops, B, there, base):
    """The same new name in one file, brought in by two branches in lines that differ."""
    seen, came = defaultdict(dict), []
    for n in tops:
        for f, lines in B[n]["lines"].items():
            if not f.endswith(".py") or f.startswith("lab/") or f not in there: continue
            for x in lines:
                for m in NAMES.finditer(x): seen[f, next(filter(None, m.groups()))].setdefault(n, set()).add(x)
    old = {f: set(re.findall(r"\w+", git("show", f"{base}:{f}"))) for f in sorted({f for (f, _), by in seen.items() if len(by) > 1})}
    for (f, name), by in sorted(seen.items()):
        if len(by) < 2 or name in old[f]: continue
        sides = []                              # those that share a line mean the same thing by it
        for n, lines in by.items():
            same = [x for x in sides if x["lines"] & lines or difflib.SequenceMatcher(None, min(x["lines"], key=len)[:200], min(lines, key=len)[:200]).ratio() > .6]          # two versions of one thing: git tells of those by itself
            sides = [x for x in sides if x not in same] + [dict(who=[m for x in same for m in x["who"]] + [n], lines=set().union(lines, *(x["lines"] for x in same)))]
        if len(sides) > 1: came.append(dict(name=name, file=f, sides=[dict(who=x["who"], line=min(x["lines"], key=len)[:160]) for x in sides]))
    return came


def who(asked, a, base, rows):
    """Is somebody at it already? By file, or by words in what a branch adds and in what its commits say. Each commit once, with the branches that hold it."""
    tips = {r[0]: r[1] for r in rows if r[0] != "HEAD"}; feed = "\n".join([*tips.values(), f"^{base}"]) + "\n"
    parents = {(w := x.split())[0]: w[1:] for x in out("rev-list", "--parents", "--topo-order", "--stdin", feed=feed).splitlines()}; holds = {c: set() for c in parents}
    for n, c in tips.items(): holds[c].add(n) if c in holds else None
    for c in parents:
        for p in parents[c]:
            if p in holds: holds[p] |= holds[c]
    look = lambda *words: [x.split("\t") for x in git("log", "--no-merges", "--format=%H\t%cr\t%s", "--stdin", *words, feed=feed).splitlines()]
    for q in asked:
        path = " " not in q and ("/" in q or bool(re.search(r"\.\w{1,5}$", q)))
        if path: hits = [r for r in look("--name-only") if len(r) == 3 or r[0] == q]; hits = [hits[i - 1] for i, r in enumerate(hits) if len(r) == 1]
        else: hits = look("-i", "-F", "--all-match", *(f"--grep={w}" for w in q.split())); hits += [r for r in look("-i", "-G", r"\b" + re.escape(q).replace(r"\ ", " ")) if r not in hits]
        print(f"\n{q}: " + (f"{len(hits)} commits" if hits else "nobody"))
        for c, when, says in hits[:12]: mine = sorted(holds[c], key=lambda n: len(n)); print(f"  {when:16} {', '.join(mine[:3])}" + (f" and {len(mine) - 3} more" if len(mine) > 3 else "") + f": {says[:110]}")


def newest(base, remote):
    """The newest commit that a quarter of the branches with work of this day are built on: what they themselves take as the next version."""
    tips = [x.split() for x in out("for-each-ref", f"refs/remotes/{remote}", f"--no-merged={base}", "--format=%(objectname) %(committerdate:unix)").splitlines()]
    last = max(int(t) for _, t in tips); tips = {c for c, t in tips if int(t) > last - 86400}
    parents = {(w := x.split())[0]: w[1:] for x in out("rev-list", "--parents", "--topo-order", "--stdin", feed="\n".join([*tips, f"^{base}"]) + "\n").splitlines()}; holds = {c: {c} & tips for c in parents}
    for c in parents:
        if len(holds[c]) >= max(3, len(tips) / 4): return c
        for p in parents[c]:
            if p in holds: holds[p] |= holds[c]
    return base


def blobs(tree):
    """{module: blob} of what lies right in src."""
    return {n.partition("/")[2][:-3]: x.split()[2] for r in git("ls-tree", "-z", tree, "src/").split("\0") if r for x, _, n in [r.partition("\t")] if n.endswith(".py")}


def one_file(code):
    import joints as parts
    sys.setrecursionlimit(5000)
    try: return parts.facts(code)
    except SyntaxError: return None


KNOWN = {}


def told(files):
    import joints as parts
    return {(what, m, why) for what, m, _, why in parts.look({m: KNOWN[b] for m, b in files.items() if KNOWN.get(b)})}


def know(known): KNOWN.update(known)


def joints(trunk, B, fit, trees):
    """(what is broken in the base already, [(one, other, what is broken only when both are in)]): every two that git can join, read as they would be together."""
    old, alone = blobs(trunk), {}
    for n in fit: alone[n] = blobs(B[n]["tree"])
    both = {}
    for i, x in enumerate(fit):
        for y in fit[i + 1:]:
            if (x, y) in trees:
                if trees[x, y]: both[x, y] = blobs(trees[x, y])
            else: both[x, y] = {m: v for m in old.keys() | alone[x].keys() | alone[y].keys() if (v := next((q[m] if m in q else None for q in (alone[x], alone[y]) if q.get(m) != old.get(m)), old.get(m)))}
    every = sorted({b for f in (old, *alone.values(), *both.values()) for b in f.values()})
    p = subprocess.run(["git", "cat-file", "--batch"], input="\n".join(every).encode() + b"\n", capture_output=True); raw, at, codes = p.stdout, 0, []
    for _ in every: end = raw.index(b"\n", at); size = int(raw[at:end].split()[2]); codes.append(raw[end + 1:end + 1 + size]); at = end + size + 2
    with ProcessPoolExecutor(min(8, os.cpu_count() or 1)) as pool: known = dict(zip(every, pool.map(one_file, codes, chunksize=4)))
    with ProcessPoolExecutor(min(8, os.cpu_count() or 1), initializer=know, initargs=(known,)) as pool:
        first, *own = pool.map(told, [old, *alone.values()]); own = dict(zip(alone, own))
        for n in fit: B[n]["broken"] = sorted(own[n] - first)
        return sorted(first), [dict(a=x, b=y, broken=new) for (x, y), all_ in zip(both, pool.map(told, both.values(), chunksize=8)) if (new := sorted(all_ - own[x] - own[y] - first))]


def lineage(base, tips):
    """For each branch, which others its last commit is part of."""
    parents = {(w := x.split())[0]: w[1:] for x in out("rev-list", "--parents", "--topo-order", "--stdin", feed="\n".join([*tips.values(), f"^{base}"]) + "\n").splitlines()}
    marks = Counter(); holds = {c: 0 for c in parents}
    for i, c in enumerate(tips.values()): holds[c] |= 1 << i
    for c in parents:          # children come before their parents
        for p in parents[c]:
            if p in holds: holds[p] |= holds[c]
    names = list(tips); return {n: [m for i, m in enumerate(names) if holds[c] >> i & 1 and m != n and (tips[m] != c or i < names.index(n))] for n, c in tips.items()}


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--base", default="origin/next"); a.add_argument("--remote", default="origin"); a.add_argument("--no-fetch", action="store_true"); a.add_argument("--out", default=str(Path(tempfile.gettempdir()) / "merge-map"))
    a.add_argument("--union", nargs="*", default=UNION, help="files in which both sides are kept where they clash")
    a.add_argument("--days", type=float); a.add_argument("--skip", nargs="*", default=[]); a.add_argument("--build"); a.add_argument("--who", nargs="+"); a.add_argument("--auto", action="store_true"); a.add_argument("--joints", action="store_true"); a = a.parse_args()
    rules = Path(tempfile.mkdtemp(prefix="mergemap-")) / "attributes"; rules.write_text("".join(f"/{f} merge=union\n" for f in a.union), "utf-8"); SETUP[:] = ["-c", f"core.attributesFile={rules.as_posix()}"]
    if not a.no_fetch: git("fetch", "--prune", a.remote)
    remote = a.remote
    if a.auto: a.base = newest(out("rev-parse", a.base), remote)
    base, trunk = out("rev-parse", a.base), out("rev-parse", f"{a.base}^{{tree}}")
    rows = [x.split("\t") for x in out("for-each-ref", f"refs/remotes/{remote}", f"--no-merged={base}", "--sort=-committerdate", f"--format=%(refname:lstrip=3)\t%(objectname)\t%(committerdate:iso-strict)\t%(committerdate:unix)\t%(authorname)\t%(ahead-behind:{base})").splitlines()]
    now = datetime.datetime.now().timestamp(); rows = [r for r in rows if r[0] != "HEAD" and not any(fnmatch.fnmatch(r[0], s) for s in a.skip) and (a.days is None or now - float(r[3]) < a.days * 86400)]
    if a.who: return who(a.who, a, base, rows)
    root = set(out("rev-list", "--max-parents=0", base).split()); strange = [r[0] for r in rows if not root & set(out("rev-list", "--max-parents=0", r[1]).split())] if any(r[0] == "gh-pages" for r in rows) else []
    B = {r[0]: dict(commit=r[1], last=r[2], by=r[4], ahead=int(r[5].split()[0]), behind=int(r[5].split()[1])) for r in rows if r[0] not in strange}
    for b, came in zip(B.values(), trials([(base, b["commit"]) for b in B.values()])):
        b["tree"], b["clash"], b["told"] = came; b["state"] = "clashes" if b["clash"] else "in it already" if b["tree"] == trunk else "fits"
    fits = [b for b in B.values() if b["state"] == "fits"]
    for b, c in zip(fits, commits([(b["tree"], base, b["commit"]) for b in fits])): b["trial"] = c
    live = [n for n in B if B[n]["state"] != "in it already"]; over = lineage(base, {n: B[n]["commit"] for n in live})
    for n in live: B[n]["inside"] = over[n]; B[n]["holds"] = [m for m in live if n in over[m]]
    tops = [n for n in live if not over[n]]; fit = [n for n in tops if B[n]["state"] == "fits"]
    for n in live:          # what it would change here, or for one that clashes, what it changed since it left
        b = B[n]; span = [trunk, b["tree"]] if not b["clash"] else [f"{base}...{b['commit']}"]
        if n in tops: b["lines"] = adds(git("diff", "--no-color", "--no-ext-diff", "--no-renames", "-U0", *span))
        b["files"] = out("diff", "--name-only", "--no-renames", *span).splitlines()
    # two and two. Two that share no file cannot clash
    meet = [(x, y) for i, x in enumerate(fit) for y in fit[i + 1:] if set(B[x]["files"]) & set(B[y]["files"])]
    tried = dict(zip(meet, trials([(B[x]["trial"], B[y]["trial"]) for x, y in meet]))); pairs = {p: dict(files=files, told=says) for p, (_, files, says) in tried.items() if files}
    before, wrong = joints(trunk, B, fit, {p: None if files else tree for p, (tree, files, _) in tried.items()}) if a.joints else ([], None)
    # one after another: the fewest quarrels first, then the smallest
    quarrels, order, left, at = Counter(n for p in pairs for n in p), [], [], base
    for n in sorted(fit, key=lambda n: (quarrels[n], len(B[n]["files"]), n)):
        [(tree, files, _)] = trials([(at, B[n]["commit"])])
        if files: left.append(dict(branch=n, clash=files)); continue
        [at] = commits([(tree, at, B[n]["commit"])]); order.append(n); B[n]["step"] = tree
    for r in left: r["with"] = sorted({m for p in pairs if r["branch"] in p for m in p if m in order})
    # work that looks alike
    there, alike = set(git("ls-tree", "-r", "-z", "--name-only", base).split("\0")), []
    whole = {n: {s for v in B[n]["lines"].values() for s in v} for n in tops}
    for i, x in enumerate(tops):
        for y in tops[i + 1:]:
            X, Y = B[x]["lines"], B[y]["lines"]; same, common = whole[x] & whole[y], set(X) & set(Y); fresh = sorted(common - there)
            if len(same) >= 8 or fresh: alike.append(dict(a=x, b=y, same=len(same), of_a=len(whole[x]), of_b=len(whole[y]), share=round(len(same) / max(1, min(len(whole[x]), len(whole[y]))), 2), new_files=fresh, where=[f for f, _ in Counter({f: len(X[f] & Y[f]) for f in common}).most_common(5)]))
    twice = names(tops, B, there, base); crowded = Counter(f for n in tops for f in B[n]["files"]).most_common(15)
    alike.sort(key=lambda r: (-r["share"], -r["same"]))
    for b in B.values(): b.pop("lines", None); b.pop("trial", None)
    keep = dict(base=a.base, base_commit=base, made=datetime.datetime.now().astimezone().isoformat(timespec="seconds"), strange=strange, branches=B, tops=tops, order=order, left=left, pairs=[dict(a=x, b=y, **v) for (x, y), v in sorted(pairs.items())], alike=alike, names=twice, crowded=crowded, broken=wrong, broken_before=before)
    folder = Path(a.out); folder.mkdir(parents=True, exist_ok=True); (folder / "map.json").write_text(json.dumps(keep, indent=1, ensure_ascii=False), "utf-8"); (folder / "map.md").write_text(page(keep), "utf-8")
    if a.build:
        at = base
        for n in order: at = out("commit-tree", B[n]["step"], "-p", at, "-p", B[n]["commit"], "-m", f"Merge {n} ({B[n]['commit'][:9]})")
        git("branch", a.build, at); print(f"{a.build} is at {at[:9]}: {len(order)} branches on {a.base}. Nothing was pushed.")
    n = Counter(b["state"] for b in B.values())
    print(f"{len(B)} branches not in {a.base} ({base[:9]}): {n['in it already']} change nothing, {len(live) - len(tops)} are inside others, {len(tops)} stand for themselves: {len(fit)} fit, {len(tops) - len(fit)} clash. {len(pairs)} pairs clash with each other. {len(order)} go in one after another, {len(left)} are left over. {len(twice)} new names stand for two things.{f' {len(wrong)} pairs break each other without a clash, and {len(before)} calls are broken in the base already.' if wrong is not None else ''}\n{folder / 'map.md'}")


def page(k):
    B = k["branches"]; short = lambda n: f"`{n}` ({B[n]['commit'][:9]})"; cell = lambda xs, m=4: ", ".join(f"`{x}`" for x in xs[:m]) + (f" and {len(xs) - m} more" if len(xs) > m else "")
    t = [f"# Merge map\n\nAgainst `{k['base']}` at {k['base_commit'][:9]}, made {k['made']}. Each branch as it stood at the commit named here: look again if it moved.\n", "## Order that merges without a clash\n"]
    t += [f"{i}. {short(n)}: {len(B[n]['files'])} files" + (f", brings {cell(B[n]['holds'], 9)}" if B[n]["holds"] else "") for i, n in enumerate(k["order"], 1)]
    t += ["\n## Left over: fits the base, but not on top of those above\n", "| branch | clashes with | in |", "|---|---|---|"] + [f"| {short(r['branch'])} | {cell(r['with'], 6)} | {cell(r['clash'])} |" for r in k["left"]]
    t += ["\n## Clashes with the base\n", "| branch | in | ahead | behind | last commit |", "|---|---|---|---|---|"] + [f"| {short(n)} | {cell(B[n]['clash'])} | {B[n]['ahead']} | {B[n]['behind']} | {B[n]['last'][:16]} |" for n in k["tops"] if B[n]["clash"]]
    t += ["\n## Pairs that clash with each other\n", "| one | other | in |", "|---|---|---|"] + [f"| `{p['a']}` | `{p['b']}` | {cell(p['files'])} |" for p in k["pairs"]]
    t += ["\n## Alike: the same lines or the same new file in both\n", "| one | other | same lines | share of the smaller | same new files |", "|---|---|---|---|---|"] + [f"| `{p['a']}` | `{p['b']}` | {p['same']} | {p['share']:.0%} | {cell(p['new_files'])} |" for p in k["alike"]]
    t += ["\n## One new name for two things: git joins these without a word\n", "| name | in | what each side means by it |", "|---|---|---|"] + [f"| `{x['name']}` | `{x['file']}` | " + "<br>".join(f"{cell(y['who'], 2)}: `{y['line'].replace('|', '/')}`" for y in x["sides"]) + " |" for x in k["names"]]
    if k["broken"] is not None:
        t += ["\n## Broken together: git joins these, and one calls what the other one took away or changed\n", "| one | other | what |", "|---|---|---|"] + [f"| `{x['a']}` | `{x['b']}` | {'<br>'.join(f'{m}.py: {why}' for _, m, why in x['broken'][:4])} |" for x in k["broken"]]
        t += ["\n## Broken in the base already\n"] + [f"- {m}.py: {why}" for _, m, why in k["broken_before"]]
        t += ["\n## Broken by itself on this base\n"] + [f"- {short(n)}: " + "; ".join(f"{m}.py: {why}" for _, m, why in b["broken"][:4]) for n, b in B.items() if b.get("broken")]
    t += ["\n## Crowded files\n"] + [f"- `{f}`: {n} branches" for f, n in k["crowded"]]
    t += ["\n## Inside others: nothing to do for these\n"] + [f"- {short(n)} is in {cell(b['inside'], 9)}" for n, b in B.items() if b.get("inside")]
    t += ["\n## In the base already: merging changes nothing\n"] + [f"- {short(n)}, last commit {b['last'][:16]}" for n, b in B.items() if b["state"] == "in it already"]
    if k["strange"]: t += [f"\nNo history in common with the base, so left out: {cell(k['strange'], 9)}"]
    return "\n".join(t) + "\n"


if __name__ == "__main__": sys.exit(main())
