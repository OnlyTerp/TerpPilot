"""How GitHub's answers are told: checks, who wrote what, and the line of a log that counts."""
import re

from .gh import clean, sent

FINE = {"SUCCESS", "NEUTRAL", "SKIPPED"}
NOISE = re.compile(r"(?i)process completed with exit code|^##\[(?:group|endgroup|debug|command|warning)|\b(?:0|no) (?:errors?|failures?)\b|continue-on-error|^\s*(?:run|shell|env):?\s")
ERROR = re.compile(r"^##\[error\]|\b(?:error|fatal|panic|\w*(?:Error|Exception))(?: ?\[?[A-Z]*\d+\]?)?: ?\S|^E {3,}\S|^\s*(?:FAILED|FAIL|not ok|✕|✗|×)[: ]+\S", re.M)
some = lambda n, what: f"{n} {what}{'' if n == 1 else 's'}"


def by(x):
    """Who wrote it. Someone who left GitHub has no name there."""
    who = (x.get("author") or {}).get("login") if "author" in x else x.get("by")
    return sent(who)[:40] or "somebody"


def tests(rollup, repo):
    """The checks of a pull request as (green, failed, running), each a list of dict(name, run)."""
    out, seen = ([], [], []), {}
    for x in rollup or []:
        run = re.match(rf"https://github\.com/{re.escape(repo)}/actions/runs/(\d+)", str(x.get("detailsUrl") or ""), re.I)
        whole = str(x.get("name") or x.get("context") or "")
        name = clean(whole, 60) or "a check"
        if "context" in x:
            state = str(x.get("state") or "").upper()
            kind = 0 if state == "SUCCESS" else 2 if state in ("PENDING", "EXPECTED") else 1
        else:
            state = str(x.get("conclusion") or "").upper()
            kind = 2 if str(x.get("status") or "").upper() != "COMPLETED" else 0 if state in FINE else 1
        key, new = (x.get("workflowName"), whole, run and run[1]), (kind == 2, str(x.get("startedAt") or ""), kind == 1)      # the whole name: long ones differ only at their end
        if key not in seen or seen[key][0] < new:       # run again, it stands there twice. The newest one counts, and of two at the same time the red one
            seen[key] = new, kind, dict(name=name, run=run[1] if run else ""), state
    good = {(k[0], k[1]) for k, v in seen.items() if v[1] == 0}
    for key, (_, kind, x, state) in seen.items():
        if not (state == "CANCELLED" and key[:2] in good):      # it made way for a newer one, and that is green
            out[kind].append(x)
    return out


def test_report(rollup):
    """A green lint job, a skipped run and a check *named* tests are three different things."""
    outcomes = {}
    for check in rollup or ():
        name = check.get("name") or check.get("context") or ""
        if not re.search(r"(?i)(?:^|[^a-z])(?:tests?|pytest|unittest|jest|vitest|specs?|e2e)(?:$|[^a-z])", name):
            continue
        state = str(check.get("state") or check.get("conclusion") or "").upper()
        if check.get("status") and check["status"] != "COMPLETED":
            state = "IN_PROGRESS" if check["status"] == "IN_PROGRESS" else "PENDING"
        label = dict(SUCCESS="passed", FAILURE="failed", ERROR="failed", SKIPPED="skipped", CANCELLED="cancelled",
                     IN_PROGRESS="running", PENDING="pending", TIMED_OUT="timed out", NEUTRAL="neutral").get(state, "unknown")
        outcomes[label] = outcomes.get(label, 0) + 1
    if not outcomes:
        return "No test results identified in GitHub checks"
    return "GitHub test checks: " + ", ".join(f"{n} {state}" for state, n in outcomes.items())

def names(xs, most=3):
    xs = list(dict.fromkeys(x["name"] for x in xs))
    return ", ".join(xs[:most]) + (f" and {len(xs) - most} more" if len(xs) > most else "")


class Checks(str):
    """The log and names are for him. Only the structured check states decide whether it passed."""


def checked(text, found, note=""):
    good, bad, going = found
    answer = Checks(text)
    answer.verdict = "checks", "failed" if bad else "unknown" if note or going or not good else "good", 0
    return answer


def state_of(good, bad, going):
    if bad:
        return f"{some(len(bad), 'check')} failed: {names(bad)}" + (f". {len(going)} still running" if going else "")
    if going:
        return f"{some(len(going), 'check')} still running, nothing has failed so far"
    return ("The check is green" if len(good) == 1 else f"All {len(good)} checks are green") if good else "No checks have shown up so far"


def refuses(reviews):
    """Whose last word is that something has to change."""
    last = {}
    for x in reviews or []:
        if x.get("state") in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED"):
            last[by(x)] = x["state"]
    return [who for who, state in last.items() if state == "CHANGES_REQUESTED"]


def reason(log):
    """The first line of a log that says what went wrong, or the last one there is."""
    lines = []
    for x in log.splitlines():
        x = x.split("\t", 2)[-1].lstrip("\ufeff")
        x = re.sub(r"^\d{4}-\d\d-\d\dT[\d:.]+Z ?|\x1b\[[0-9;]*[A-Za-z]", "", x)
        x = re.sub(r"^\d{4}-\d\d-\d\dT[\d:.]+Z ?", "", x)[:500]
        if x.strip() and not NOISE.search(x):
            lines.append(x)
    first = next((x for x in lines if ERROR.search(x)), lines[-1] if lines else "")
    return clean(re.sub(r"^##\[error\]|^E {3,}", "", first), 240)
