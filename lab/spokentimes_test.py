"""Many numbers in one sentence, "fifteen eighteen twelve ...", in every language but English: looking for a time of day in them takes no more than some work for each. It took twice as much with each number, and all of the program stood still for minutes.
And what is found is what the plain pattern finds, piece by piece. No window, no model, no sound.

    python lab/spokentimes_test.py           every language, each in a process of its own that is ended when it hangs
    python lab/spokentimes_test.py ar vi     only these
"""
from here import ROOT
import random, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
import tongue
WAIT = 40           # seconds for one language, which needs two or three. Only to end one that hangs: what counts is the number of steps


def growth(c, w, d):
    """How often a piece of a time is looked for, with 15, 30 and 60 numbers: alone, in front of other words, and in the sentences that hold a time."""
    say = {}
    for n, x in enumerate(d["numbers"]["words"]): say.setdefault(n, x)
    for x, n in d["numbers"]["more"].items(): say.setdefault(n, x)
    some = [say[n] for n in (15, 18, 12, 14, 17, 19, 13, 16, 11, 10) if n in say] or [say[n] for n in (8, 10, 3, 7)]
    glue, at = "" if w.packed else " ", d["when"]["at"][0]
    forms = ["{h}", at + glue + "{h}", *sorted((p for ps in d["when"]["clock"].values() for p in ps if "{h}" in p and "{m}" in p), key=len)[:2]]
    asks = [tongue.spread(p)[0] for english, ps in d["do"].items() if "{when}" in english for p in ps]
    steps, look = [0], tongue.Clock.piece
    def counted(self, said, at): steps[0] += 1; return look(self, said, at)
    tongue.Clock.piece = counted
    most = 0
    for form in forms:
        for ask in ("{when}", "{when} Zebra Kiwi", *asks):
            took = []
            for many in (15, 30, 60):
                numbers = iter(some * 10)
                run = " ".join(re.sub(r"\{[hm]\}", lambda m: next(numbers), form) for _ in range(many // form.count("{")))
                steps[0] = 0; tongue.en(ask.replace("{when}", run).replace("{words}", "Zebra")); took.append(steps[0])
            most = max(most, took[2])
            if took[1] > 4 * took[0] + 20 or took[2] > 4 * took[1] + 20: return f"{ask} with {form}: {took} steps for 15, 30 and 60 numbers"
    tongue.Clock.piece = look
    return "" if most else "no time was looked for"


def same(c, w, d):
    """The pattern as it reads, for sentences that are short enough for it: the first end with so many words behind it has to be the same, up to ten pieces."""
    k, R = w.clock, random.Random(c)
    one = "|".join([tongue.either([*k.days, *k.part]), *(re.sub(r"\(\?P<\w>", "(?:", rule.pattern.removesuffix("(?: |$)")) for rule, _ in k.clocks), tongue.either(d["when"]["at"])])
    row = rf"(?:{one})(?:(?: |(?<='))(?:{one}))"
    ways = [rf"(?: \S+){{{i}}}$|(?: \S+){{{j}}}$" for i, j in ((0, 1), (0, 2), (1, 2), (1, 4), (2, 5))]
    rules = [(re.compile(rf"{row}{{0,9}}(?={way})"), re.compile(way)) for way in ways]
    every, plain = re.compile(rf"{row}*(?= |$)"), list(k.days) + list(k.part) + [tongue.plain(x) for x in d["when"]["at"]]
    clocks, numbers = [p for ps in d["when"]["clock"].values() for p in ps], [x for x, n in w.numbers.items() if n < 60]
    number = lambda m=None: R.choice(numbers) if R.random() < .8 else str(R.randrange(24))
    found = 0
    for turn in range(150):
        if turn % 3: said = " ".join(R.choice([R.choice(plain), re.sub(r"\{[hm]\}", number, R.choice(clocks)), number()]) for _ in range(R.randint(1, 4)))
        else: said = " ".join(R.sample(list(k.days), 3) * 4)[:400]         # about ten pieces and more: only so many are one time
        said = tongue.plain(said + R.choice(["", " Zebra", " Zebra Kiwi"]))
        ends = k.runs(said, 0)
        for rule, way in rules:
            want, got = rule.match(said), next((e for e in ends if way.match(said, e)), None)
            if (want and want.end()) != got: return f"{said!r}: the time ends at {got}, and in the pattern at {want and want.end()}"
            found += got is not None
        want = every.match(said)
        if want and want.end() != k.whole(said, 0): return f"{said!r}: all of the time ends at {k.whole(said, 0)}, and in the pattern at {want.end()}"
    return "" if found > 50 else f"only {found} times were found"


def look(c):
    try: r = subprocess.run([sys.executable, __file__, "in", c], capture_output=True, encoding="utf-8", errors="replace", timeout=WAIT)
    except subprocess.TimeoutExpired: return c, f"hangs: more than {WAIT} seconds"
    return c, "" if not r.returncode else (r.stdout + r.stderr).strip()[-600:]


if sys.argv[1:2] == ["in"]:
    c = sys.argv[2]; tongue.use(c); w, d = tongue.known(c), tongue.ALL[c]
    sys.exit(growth(c, w, d) or same(c, w, d) or 0)
if unknown := set(sys.argv[1:]) - tongue.ALL.keys(): sys.exit(f"Unknown languages: {sorted(unknown)}")
bad = []
with ThreadPoolExecutor(4) as pool:
    for c, wrong in pool.map(look, [c for c in tongue.ALL if not sys.argv[1:] or c in sys.argv]):
        print("FAIL" if wrong else "PASS", c, wrong, flush=True); bad += [c] if wrong else []
tongue.use("es")
for said, want in (("recuérdame mañana a las siete y media llamar a Ana", "remind me tomorrow at 7:30 to llamar a Ana"), ("recuérdame " + "a las ocho " * 11 + "llamar a Ana", None)):
    ok = tongue.en(said) == (want or said); print("PASS" if ok else "FAIL", said[:60], "" if ok else tongue.en(said)); bad += [] if ok else [said]
def build_failed_unnamed():
    import os, tempfile
    from pathlib import Path
    from types import SimpleNamespace
    from here import SCRATCH
    sys.path.append(str(Path(ROOT).parent / "kit"))
    import practice
    addon, host = practice.load(Path(ROOT).parent / "addons" / "build")
    mod = addon.module
    was_prog = mod.project.program
    mod.project.program = lambda name, r: [sys.executable]
    try:
        with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
            proj = Path(tmp) / "app"
            proj.mkdir()
            (proj / "build.gradle").write_text("", "utf-8")
            out = ("com.example.ParserTest > handlesEmpty() FAILED\n"
                   "    java.lang.AssertionError at ParserTest.java:10\n"
                   "com.example.ParserTest > handles edge case FAILED\n"
                   "    java.lang.AssertionError at ParserTest.java:20\n"
                   "2 tests completed, 2 failed\nBUILD FAILED in 1s\n")
            cmd = mod.project.Looked(str(proj)).find("test")
            done = mod.Done(cmd, SimpleNamespace(how="ended", code=1, took=1.0, text=lambda: out))
            addon.real.done[os.path.normcase(str(proj)), "test"] = done
            try:
                addon.serve(dict(do="build", act="run", what="test", failed=True, folder=str(proj)), None)
                ok, detail = False, f"silently ran partial failed list: {host.asked}"
            except RuntimeError as e:
                ok, detail = "which tests failed" in str(e), str(e)
            print("PASS" if ok else "FAIL", "unnamed failing test is not silently skipped on rerun", "" if ok else detail)
            if not ok: bad.append("build_failed_unnamed")
    finally:
        mod.project.program = was_prog
build_failed_unnamed()
sys.exit(bool(bad))
