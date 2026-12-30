"""A new test says itself how it runs, in one of its own first lines, and lab/check.py takes it at its word. Two changes that each add a test then share no file.

    # check.py: runs                            it runs here, with nothing behind its name
    # check.py: strict                          the same, and it gets no second try
    # check.py: runs words | runs table en      it runs twice, with these words
    # check.py: strict | runs words             several of them side by side
    # check.py: elsewhere, a real Chrome        it does not run here, and what it needs

What stands in the lists of lab/check.py counts first.
"""
import re
from pathlib import Path

OWN = re.compile(r"(?m)^# check\.py: *(.*?) *$")


def name(test): return re.sub(r"_test$", "", Path(test.split()[0]).stem)          # as in check.py


def words_of(text):
    """(what to run behind the name, is it strict, why it does not run here) from the first lines of a test, or nothing when it says nothing. Raises when that makes no sense."""
    if not (m := OWN.search("\n".join(text.splitlines()[:25]))): return None
    runs, strict, why = [], False, ""
    for part in (x.strip() for x in m[1].split("|")):
        word, _, rest = part.partition(" ")
        if part == "strict": strict = True
        elif word == "runs": runs.append(rest.strip())
        elif part.startswith("elsewhere, ") and len(part) > 12: why = part[11:].strip()
        else: raise ValueError(f"{part!r} after # check.py: is none of runs, strict, or elsewhere with what it needs")
    if why and (runs or strict): raise ValueError("after # check.py: it cannot run here and elsewhere")
    if len(set(runs)) != len(runs): raise ValueError("after # check.py: the same words stand there twice")
    return [] if why else runs or [""], strict, why


def lists(folder, tests, strict, elsewhere):
    """Takes in what the tests in this folder say, unless they are on one of the lists. Gives what makes no sense: (file, line, what)."""
    bad, there = [], {name(t) for t in tests} | set(elsewhere)
    for p in sorted(folder.glob("*_test.py")):
        if name(p.name) in there: continue
        with p.open(encoding="utf-8-sig", errors="replace") as f: head = f.read(4000)
        try: said = words_of(head)
        except ValueError as e: bad.append((p, 1, str(e))); continue
        if not said: continue
        tests += [f"{p.name} {words}".strip() for words in said[0]]
        if said[1]: strict.add(name(p.name))
        if said[2]: elsewhere[name(p.name)] = said[2]
    return bad
