"""Runs the lab's tests where there is no Windows, as far as that goes: for coding agents and people on Linux or a Mac.

    python lab/elsewhere.py lab/choices_test.py plain     one test, or any script, with what it takes
    python lab/elsewhere.py all                           every test of lab/check.py, four at a time
    python lab/elsewhere.py all part 1/4                  a quarter of them, for whoever has little time for one command
    python lab/elsewhere.py all parts rules               only the tests with these names
    python lab/elsewhere.py all ... against FILE          what is worse than in the scores of an earlier run: --keep FILE writes them

Four things can come of it, and only the first is a pass:

    passed          it ran to its end, and nothing it asked for was missing
    failed          something is wrong, and it did not have to do with Windows
    needs Windows   it asked for something only Windows can do. Such a call raises "needs Windows: user32.X", and it is written down even when the program catches it: a test that went on after that has shown nothing
    timed out

A pass here is a good sign and no more: files, paths and programs are Linux' own. What counts is lab/check.py on Windows, which GitHub runs for every change.
lab/elsewhere/windows.py is what stands in. Exit code: 0 passed, 1 failed or timed out, 77 needs Windows.
"""
import json, os, re, shutil, signal, subprocess, sys, tempfile, threading, time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LAB = Path(__file__).resolve().parent
TOP, STAND = LAB.parent, LAB / "elsewhere"
PASSED, FAILED, NEEDS, LATE = "passed", "failed", "needs Windows", "timed out"
CODES = {PASSED: 0, FAILED: 1, NEEDS: 77, LATE: 1}


def surroundings(own):
    """What the test finds around it: a temp folder, settings and data of its own."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("TERPPILOT_", "ELSEWHERE_"))}
    return {**env, "TEMP": str(own), "TMP": str(own), "TMPDIR": str(own), "HOME": str(own), "TERPPILOT_SETUP": str(own / "none.toml"), "TERPPILOT_DATA": str(own / "data"), "TERPPILOT_LAB": f"elsewhere-{own.name}", "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1",
            "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": os.pathsep.join(filter(None, (str(STAND), env.get("PYTHONPATH")))), "ELSEWHERE_SAID": str(own / "said.jsonl"), "ELSEWHERE_HOME": str(own)}


def verdict(code, rows, text):
    """What came of it, and the first reason."""
    needed = [r for r in rows if r[0] == "needs"]; wrong = [x.strip() for x in text.splitlines() if re.match(r"\s*(FAIL|BAD|WRONG)\b", x)]
    if needed: return NEEDS, f"{needed[0][1]} ({needed[0][2]})" + {0: ", and it went on without", None: ", and then it did not end"}.get(code, "")
    if code is None: return LATE, ""
    if code == 0 and not wrong: return PASSED, ""
    ends = [x.strip() for x in text.splitlines() if re.match(r"\w[\w.]*(Error|Exception|Exit|Interrupt|Expired)\b", x)]
    return FAILED, (wrong or ends[-1:] or text.splitlines()[-1:] or [f"exit {code}"])[0]


def run(words, limit=None, show=False, folder=None):
    """One script: (what came of it, the first reason, seconds, what it printed, what it asked for)."""
    own = Path(tempfile.mkdtemp(prefix="elsewhere-", dir=folder)); start = time.perf_counter()
    try:
        with open(own / "printed.txt", "w+b") as printed:
            p = subprocess.Popen([sys.executable, *words], cwd=TOP, env=surroundings(own), stdin=None if show else subprocess.DEVNULL, stdout=None if show else printed, stderr=None if show else subprocess.STDOUT, start_new_session=not show)
            try: code = p.wait(limit)
            except subprocess.TimeoutExpired: code = None
            finally:
                if not show:          # it, and what it left running
                    try: os.killpg(p.pid, signal.SIGKILL)
                    except ProcessLookupError: pass
                    p.wait()
            printed.seek(0); text = printed.read().decode("utf-8", "replace")
        said = own / "said.jsonl"; rows = [json.loads(x) for x in said.read_text("utf-8").splitlines()] if said.is_file() else []
        return *verdict(code, rows, text), time.perf_counter() - start, text, rows
    finally: shutil.rmtree(own, ignore_errors=True)


def one(words):
    what, why, seconds, _, rows = run(words, show=True); needed = Counter(r[1] for r in rows if r[0] == "needs"); told = Counter(r[1] for r in rows if r[0] == "told")
    print(f"\n{what}{': ' + why if why and what != PASSED else ''}, after {seconds:.1f} s", file=sys.stderr)
    if needed: print(f"asked Windows for: {', '.join(needed)}", file=sys.stderr)
    if told: print(f"was told of a PC with no window and an empty registry by: {', '.join(told)}", file=sys.stderr)
    return CODES[what]


def main(words):
    if os.name == "nt": print("This is Windows, so nothing has to stand in for it: python lab/check.py"); return 2
    if not words or words[0] in ("-h", "--help"): print(__doc__); return 2
    return one(words) if words[0] != "all" else every(words[1:])


def every(words):
    sys.path.insert(0, str(LAB)); import check
    take = lambda word: words.pop(words.index(word) + 1) if word in words[:-1] else None
    part, against, keep, limit = take("part"), take("against"), take("--keep"), float(take("--limit") or 60); loud = "-v" in words; names = [x for x in words if x not in ("part", "against", "--keep", "--limit", "-v")]
    if unknown := set(names) - set(map(check.name, check.TESTS)): print(f"There is no test called {', '.join(sorted(unknown))}. These are there: {', '.join(map(check.name, check.TESTS))}"); return 2
    picked = [t for t in check.TESTS if not names or check.name(t) in names]
    if part: n, of = map(int, part.split("/")); picked = picked[n - 1::of]
    folder, lock, scores = Path(tempfile.mkdtemp(prefix="elsewhere-all-")), threading.Lock(), {}

    def test(t):
        what, why, seconds, text, _ = run([str(LAB / t.split()[0]), *t.split()[1:]], limit, folder=folder)
        with lock:
            scores[t] = [what, why]; print(f"{what:14}{t:58.58}{seconds:6.1f} s  {why[:200]}", flush=True)
            if loud and what != PASSED: print("\n".join("      " + x[:400] for x in text.splitlines()[-25:]), flush=True)
    try:
        with ThreadPoolExecutor(int(os.environ.get("CHECK_AT_ONCE") or 4)) as pool: list(pool.map(test, picked))
    finally: shutil.rmtree(folder, ignore_errors=True)
    if keep: Path(keep).write_text(json.dumps({**(json.loads(Path(keep).read_text("utf-8")) if Path(keep).is_file() else {}), **scores}, indent=1), "utf-8")
    n = Counter(x[0] for x in scores.values()); print(f"\n{len(scores)} tests: " + ", ".join(f"{n[x]} {x}" for x in (PASSED, FAILED, NEEDS, LATE)))
    if not against: return int(bool(n[FAILED] or n[LATE]))
    was = json.loads(Path(against).read_text("utf-8")); worse = [t for t, x in scores.items() if t in was and was[t][0] != x[0] and (was[t][0] == PASSED or x[0] in (FAILED, LATE))]
    for t in worse: print(f"WORSE  {t}: {was[t][0]} before, {scores[t][0]} now: {scores[t][1][:300]}")
    print("nothing is worse than before" if not worse else f"{len(worse)} worse than before"); return int(bool(worse))


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
