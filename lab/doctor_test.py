"""The health check's own reasoning: which of its lines to begin with, and what it makes of what Windows says. Nothing of this PC is looked at.

    python lab/doctor_test.py [first ...]
"""
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import doctor as d
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True)


def line(name, fix="", needed=True):
    return dict(name=name, ok=not fix, needed=needed, seen="", fix=fix)


def first():
    """The one thing to do."""
    sign, again = line("Signed in to Claude", "Run start.cmd and click Sign in"), d.AGAIN + ". It offers to install it"
    check("nothing wrong: nothing to do, and how to start", d.first([line("Windows")]) is None and "start.cmd" in d.last_words([line("Windows")]))
    check("  advice alone is no reason to hold him up", d.first([line("Window", "x", needed=False)]) is None)
    one = d.first([line("Cua Driver", again), sign, line("Claude Code", d.AGAIN), line("Speech", d.AGAIN + ". It gets the speech models")])
    check("one repair that mends three is said once, and before the sign-in", one["name"] == "Cua Driver" and one["also"] == ["Claude Code", "Speech"], one)
    one = d.first([line("Cua Driver", again), sign, line(d.ROOTS[-1], "Start the program it belongs to")])
    check("a dead proxy comes before what cannot be fetched through it", one["name"] == d.ROOTS[-1], one)
    one = d.first([line("Speech", d.AGAIN + " -Gpu off. Then the processor does the hearing"), line("Cua Driver", again)])
    check("another way to run it is not the same repair", one["name"] == "Cua Driver" and not one["also"], one)
    text = d.last_words([line("Windows"), sign])
    check("only the sign-in: said so, and nothing to check again", d.first([line("Windows"), sign])["fix"] == sign["fix"] and "All that is left" in text and "again" not in text, text)
    check("it runs: closed first, or the repair refuses", d.first([line("Cua Driver", again)], True)["fix"].startswith("Close TerpPilot") and not d.first([sign], True)["fix"].startswith("Close"))
    text = d.last_words([line("Cua Driver", again), sign, line("Claude Code", again)])
    check("the words at the end: what, how, and how many are left", "for: Cua Driver, Claude Code" in text and again in text and "1 more waits" in text, text)


if __name__ == "__main__":
    want = sys.argv[1:]
    for part in (first,):
        if not want or part.__name__ in want:
            part()
    print(f"\n{good} of {good + bad}")
    sys.exit(bool(bad))
