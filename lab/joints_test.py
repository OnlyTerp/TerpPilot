"""lab/joints.py finds what two lanes break in each other, and says nothing about what is right. Then the same for all of src.

    python lab/joints_test.py
"""
import testpc          # also when run as a file
import sys
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
import joints

BAD = []


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else f"| {more}")
    if not ok: BAD.append(what)


def of(**parts):
    """What does not fit in these parts: (kind, line)."""
    return [(kind, m, line) for kind, m, line, _ in joints.look({m: joints.facts(text) for m, text in parts.items()})]


DESK = "def boxes(window, most=3): return []\nLIMIT = 3\nclass Desk:\n    def press(self, what, *, twice=False): return what\n"
check("nothing wrong, nothing said", of(desk=DESK, book="import desk\ndef save(w):\n    return desk.boxes(w) or desk.boxes(w, most=1) or desk.LIMIT\n") == [])
got = of(desk=DESK.replace("boxes", "windows"), book="def save(w):\n    import desk\n    return desk.boxes(w)\n"); check("one lane renames a function, and the other one still calls it", got == [("gone", "book", 3)], got)
got = of(desk=DESK.replace("window, most=3", "most"), book="import desk\ndesk.boxes(1, 2)\ndesk.boxes(1)\ndesk.boxes(window=1)\n"); check("it takes something else now", got == [("asked", "book", 2), ("asked", "book", 4)], got)
got = of(bulk="class Bulk:\n    def one(self, step):\n        self.batch = getattr(step, 'mark', None)\n        return self.batch([1])\n    def batch(self, items): return items\n"); check("a value takes the place of a function: the two meanings of batch, as it was on Dec 30", got == [("twice", "bulk", 4)], got)
got = of(a="class First:\n    def go(self): return self.lost\n", b="class Other:\n    kept = 1\n    def go(self): return self.kept\n"); check("a value that nobody sets", got == [("nowhere", "a", 2)], got)
check("a parameter with the name of a part is not that part", of(desk=DESK, book="import desk\ndef save(desk): return desk.anything\n") == [])
check("asked for only where it is there", of(desk=DESK, book="import desk\nx = desk.new if hasattr(desk, 'new') else 1\ntry: y = desk.other\nexcept AttributeError: y = 2\n") == [])
check("a function handed over is no plain value", of(a="class First:\n    def __init__(self, say): self.say = say\n    def go(self): return self.say('x')\n    def say(self, text): return text\n") == [])
check("what the class is made from counts too", of(desk=DESK, book="import desk\nclass Big(desk.Desk):\n    def go(self): return self.press('x', twice=True)\n") == [])
got = of(desk=DESK, book="import desk\nclass Big(desk.Desk):\n    def go(self): return self.press('x', often=True)\n"); check("  and a word it does not know is said", got == [("asked", "book", 3)], got)
check("any number of things handed on says nothing", of(desk=DESK, book="import desk\ndef go(*a, **k): return desk.boxes(*a, **k)\n") == [])

if __name__ == "__main__":
    check("every part of src fits the others", not joints.main(Path(__file__).resolve().parents[1]))
    print(f"{len(BAD)} failed" if BAD else "all good"); sys.exit(bool(BAD))
