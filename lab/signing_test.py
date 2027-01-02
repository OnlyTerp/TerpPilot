"""The two release workflows, gone through as GitHub would: with signing switched off everything is as it was before there was any, with it on only signed files go out, and what stops a release still stops it.
Also who can get at the secrets. It reads the files and works out which jobs run. No internet and no window.

    python lab/signing_test.py
"""
import copy
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "release" / "public" if (ROOT / "release" / "public").is_dir() else ROOT        # before the export the files lie in two places
sys.stdout.reconfigure(encoding="utf-8")
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[-900:]}", flush=True)


def flow(name): return yaml.safe_load((PUBLIC / ".github/workflows" / name).read_text("utf-8"))
def needs(job): return [n] if isinstance(n := job.get("needs", []), str) else n


def value(text, results, switches):
    """An expression of GitHub's, as far as these files use them."""
    text = re.sub(r"^\$\{\{|\}\}$", "", str(text).strip()).strip()
    text = text.replace("&&", " and ").replace("||", " or ").replace("!cancelled()", "True")
    text = re.sub(r"needs\.([\w-]+)\.result", r"needs['\1']", re.sub(r"vars\.(\w+)", r"vars.get('\1', '')", text))
    return eval(text, {"__builtins__": {}}, dict(needs=results, vars=switches))          # anything else that GitHub knows is an error here


def run(jobs, switches=(), broken=()):
    """job -> success, failure or skipped. A condition that asks for no status only counts when everything before it went well, and there a job that was skipped is none that did."""
    switches, results = dict.fromkeys(switches, "yes") if not isinstance(switches, dict) else switches, {}
    def before(name): return {x for n in needs(jobs[name]) for x in (n, *before(n))}
    while len(results) < len(jobs):
        name = next(n for n in jobs if n not in results and all(x in results for x in needs(jobs[n])))
        rule = str(jobs[name].get("if", ""))
        ready = "cancelled()" in rule or all(results[x] == "success" for x in before(name))
        results[name] = "skipped" if not ready or rule and not value(rule, results, switches) else "failure" if name in broken else "success"
    return results


def takes(jobs, name, results, switches=()):
    """Which artifact this job works with."""
    return [value(s["with"]["name"], results, dict.fromkeys(switches, "yes")) if "${{" in s["with"]["name"] else s["with"]["name"] for s in jobs[name]["steps"] if "download-artifact" in s.get("uses", "")]


# ---- Windows ----
jobs = flow("release.yml")["jobs"]
off = run(jobs)
check("switched off: tested, made, tried and published, and nothing is signed or attested", off == dict(test="success", make="success", sign="skipped", **{"try": "success"}, publish="success", attest="skipped"), off)
check("  and it is the ZIP from make that is tried and goes out", takes(jobs, "try", off) == takes(jobs, "publish", off) == ["release"], (takes(jobs, "try", off), takes(jobs, "publish", off)))
check("  any other word than yes is off as well", all(run(jobs, dict(SIGN_WINDOWS=x, ATTEST_RELEASES=x)) == off for x in ("", "no", "true", "1")))
on = run(jobs, ["SIGN_WINDOWS"])
check("switched on: the signed one is what is tried and what goes out", on["sign"] == on["try"] == on["publish"] == "success" and takes(jobs, "try", on) == takes(jobs, "publish", on) == ["release-signed"], on)
both = run(jobs, ["SIGN_WINDOWS", "ATTEST_RELEASES"])
check("attested is what went out", both["attest"] == "success" and takes(jobs, "attest", both) == ["release-signed"] and takes(jobs, "attest", run(jobs, ["ATTEST_RELEASES"])) == ["release"], both)
for switches in ([], ["SIGN_WINDOWS"], ["ATTEST_RELEASES"], ["SIGN_WINDOWS", "ATTEST_RELEASES"]):
    for name in ("test", "make", "try", *["sign"] * ("SIGN_WINDOWS" in switches)):
        r = run(jobs, switches, [name]); check(f"{name} fails, with {' and '.join(switches) or 'nothing'} on: nothing goes out", r["publish"] == r["attest"] == "skipped", r)
r = run(jobs, ["ATTEST_RELEASES"], ["attest"]); check("attesting fails: the release is out all the same", r["publish"] == "success", r)
plain = copy.deepcopy(jobs); del plain["publish"]["if"]; check("(without its condition, publish would never run while signing is off: this test sees that)", run(plain)["publish"] == "skipped")

# ---- the Mac ----
mac = flow("mac-release.yml")["jobs"]
check("Mac, switched off: a tag starts nothing", set(run(mac).values()) == {"skipped"}, run(mac))
check("  switched on: all of it", set(run(mac, ["SIGN_MAC"]).values()) == {"success"}, run(mac, ["SIGN_MAC"]))
for name in ("build", "sign"): r = run(mac, ["SIGN_MAC"], [name]); check(f"  {name} fails: nothing goes out", r["publish"] == "skipped", r)
out = next(s["run"] for s in mac["publish"]["steps"] if "gh release create" in s.get("run", ""))
check("  it never becomes the newest release, for that is where the copies on Windows look", "--latest=false" in out, out)

# ---- the secrets ----
AT = {"release.yml": ("v*", {"sign": "signing"}), "mac-release.yml": ("mac-v*", {"sign": "signing-mac"})}
for path in sorted((PUBLIC / ".github/workflows").glob("*.yml")):
    whole = yaml.safe_load(path.read_text("utf-8")); starts = whole[True]          # YAML reads "on" as yes
    tag, may = AT.get(path.name, ("", {}))
    if may: check(f"{path.name}: only a tag {tag} starts it, and never a pull request", starts == {"push": {"tags": [tag]}} and whole["permissions"] == {"contents": "read"}, starts)
    has = {n: j.get("environment") for n, j in whole["jobs"].items() if re.search(r"\bsecrets\b", str(j)) or "environment" in j}
    check(f"{path.name}: secrets only where the owner has to click first", has == may, has)
    for n, j in whole["jobs"].items():
        if n in may or "id-token" in (j.get("permissions") or {}):
            loose = [s["uses"] for s in j["steps"] if "uses" in s and not re.search(r"@[0-9a-f]{40}$", s["uses"])]
            check(f"  {n}: each action by its exact commit", not loose, loose)
            check(f"  {n}: it can write nothing into the project", (j.get("permissions") or whole["permissions"]).get("contents", "none") in ("read", "none"), j.get("permissions"))
check("the job that has the Mac certificate compiles nothing", not re.search(r"\bswift\b", str(mac["sign"])) and "--ready" in str(mac["sign"]))

# ---- code/clipboard: denied or stopped ctrl+v must restore the clipboard immediately ----
sys.path.insert(0, str(ROOT))
import time as _time
import addons.code.clipboard as code_clip
class _Stop(Exception): pass
class _MockLent(code_clip.Lent):
    TAKES = 2
    def lend(self):
        self.ready.set()
        self.done.wait()
        end = _time.monotonic() + self.TAKES
        while self.waits() and not self.over.is_set() and _time.monotonic() < end:
            _time.sleep(.01)
        self.given.set()
_old_owing = code_clip.Lent.owing
try:
    for _exc in (PermissionError("he said no"), _Stop("stopped")):
        code_clip.Lent.owing = None
        _l = _MockLent("x = 1\ny = 2")
        try:
            with _l:
                _l.press(lambda e=_exc: (_ for _ in ()).throw(e))
        except type(_exc):
            pass
        _blocked = False
        try:
            with _MockLent("a = 1\nb = 2") as _l2:
                _l2.seen = True
        except RuntimeError:
            _blocked = True
        check(f"clipboard restores immediately after {type(_exc).__name__} during press",
              not _l.pressed and not _l.late and _l.given.is_set() and not _blocked,
              (_l.pressed, _l.late, _l.given.is_set(), _blocked))
        code_clip.close()
finally:
    code_clip.close()
    code_clip.Lent.owing = _old_owing

print(f"\n{good} of {good + bad}"); sys.exit(bool(bad))
