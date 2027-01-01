"""The add-on's own test. python kit/kit.py check NAME runs it, and so does python test.py. kit/practice.py says what a and host can do."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

a, host = load(__file__)
assert a.quick("flip a coin", None) == dict(do="dice", sides=2)
assert a.quick("roll two dice", None) == dict(do="dice", sides=6, n=2)
assert a.quick("flip the image", None) is None, "it took a sentence that is not its own"
assert re.fullmatch(r"\d and \d, \d+ together\.", a.serve(dict(do="dice", sides=6, n=2), None))
assert {a.serve(dict(do="dice", sides=2), None) for _ in range(60)} == {"Heads.", "Tails."}
try:
    a.serve(dict(do="dice", sides=0.5), None)
    raise SystemExit("a die with no sides was rolled")
except ValueError:
    pass
for invalid in (dict(sides=0), dict(n=0), dict(sides=6.5), dict(n=1.5), dict(n=True)):
    try:
        a.serve(dict(do="dice", **invalid), None)
    except ValueError:
        pass
    else:
        raise AssertionError(f"rolled with invalid values: {invalid}")
assert not host.asked and not host.aloud, "rolling dice needs no yes and no voice"
print("ok")
