"""An answer that is said while it is being written: the same sentences at the same moment as when all of it was read again with every bit, without that work.

    python lab/speechflow_test.py [seed]        no window, no sound, no voice
"""
import random, re, sys, threading
from pathlib import Path
from unittest.mock import patch
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import aloud, nearby, speech
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


def flow(self):
    """LocalVoice.flow as it was: it reads all of the answer with every bit. What it says, and when, is what counts."""
    self.ahead = a = dict(text="", at=0, cut=False)

    def add(bit):
        a["text"] += bit
        ends = [m.end() for m in re.finditer(r"[.!?…][\"'”’)]*\s", a["text"]) if not aloud.SHORT.search(a["text"][:m.start() + 1].rsplit("\n", 1)[-1])]
        with self.lock:
            if ends and ends[-1] > a["at"] and not a["cut"] and a["text"][:ends[-1]].count("```") % 2 == 0:
                new, a["at"] = a["text"][a["at"]:ends[-1]], ends[-1]
                self.put(new)
    return add


def voice():
    v = object.__new__(speech.LocalVoice)
    v.lock, v.live, v.saying, v.halt, v.out = threading.RLock(), True, [], None, []
    v.on_event = v.push = lambda *_, **__: None
    v.put = lambda text, whole=False, *, sequence=None: v.out.append((text, whole))
    return v


def differs(bits, cut=None):
    """The first bit after which the two are not the same, or None. cut: he talks into it before this one."""
    old, new = voice(), voice(); says, said = flow(old), new.flow()
    for i, bit in enumerate(bits):
        if i == cut: old.hush(); new.hush()
        says(bit); said(bit)
        if (old.out, old.ahead) != (new.out, new.ahead): return i, bits[:i + 1], old.out[-2:], new.out[-2:], old.ahead["at"], new.ahead["at"]
    text = "".join(bits); old.say(text); new.say(text)
    if (old.out, old.ahead) != (new.out, new.ahead): return "say", bits, old.out[-2:], new.out[-2:]


# ---- word timings and how much was heard before a pause
wav = nearby.clip([.5] * 1600)  # a tenth of a second at 16000 Hz
times = speech.Times()
times.sound(1, "hello", wav[:24] + bytes(4) + wav[28:])
check("a zero sample rate leaves no word timings", not times.made, times.made)
times.sound(1, "hello", wav)
check("a 16000 Hz clip records the word and duration", times.made[1] == [("hello", 0.0, .08), ("", .1, .1)], times.made)


def paused(share):
    v = voice()
    v.times = speech.Times()
    v.saying = [[1, "hello", True, .25, None, None]]
    v.paused(1, share)
    return v.saying[0][3]


check("a non-finite share leaves progress unchanged", paused(float("nan")) == paused(float("inf")) == .25)
check("a boolean leaves progress unchanged", paused(True) == .25)
check("the share heard stays between zero and one", [paused(x) for x in (1.5, -.2, .4)] == [1.0, 0.0, .4])


# ---- by hand: every way to cut these in two and in three, and letter by letter
CASES = ["He said \"Go.\" Then he left. ", "Wait…”’) Yes. ", "Ask Dr. Who. Or J. Smith, e.g. now. ", "1. Milk.\n12. Eggs.\n123. Bread. ", "It costs 12. Fine. ", "On\n7. Next. ", "It is Jan. 5. Sept. 9. ",
         "So. ```a. b. \nc! ``` Done. ", "```` a. ``` b. `` ` c. ", "One.\n\nTwo.\r\nThree.\u00a0Four.\u3000", "...  ?! \"\" .\" ", "АБ. Да. 你好。 好. é. É. ", "aDr. xMr. _St. 5St. ", "x" * 30 + ". " + "y" * 30 + " Mr. z. ", "no end at all", "", ". ", "\n. \n1. ", ".\"\"\"\"\"\"\"\" a. "]
wrong = None
for text in CASES:
    n = len(text)
    for bits in [[text], [*text], [*text, "", ""]] + [[text[:i], text[i:j], text[j:]] for i in range(n + 1) for j in range(i, n + 1)]:
        wrong = wrong or differs(bits)
check("cut anywhere, the same is said at the same moment", not wrong, wrong)

# ---- by chance
PARTS = ["Dr", "Mr", "Mrs", "Prof", "St", "No", "vs", "approx", "e.g", "i.e", "Inc", "Ltd", "Jan", "sept", "Dec", "A", "J", "É", "Ж", "1", "12", "123", "07", "3.14", "the lazy dog", "river", "word", "Да", "нет", "你好。", "はい！", "مرحبا", "🙂", "`", "``", "```", "```py\n", "\n```\n", "a.b", "http://x.com/a.b?c=d", "- ", "Should I", "x" * 25]
MARKS = [".", ".", ".", ".", "!", "?", "…", "...", "?!", "", "", ",", ":", "。"]
CLOSE = ["", "", "", "", "\"", "'", "”", "’", ")", ".\"", "\")", "'\"”’)", "]", "**"]
SPACE = [" ", " ", " ", " ", "", "\n", "\n\n", "\t", "\r\n", "  ", "\u00a0", "\u3000", "\u2028", "\x1c"]
seed = int(sys.argv[1]) if len(sys.argv) > 1 else 20261229
r, wrong, spoke, cuts, fenced, stopped = random.Random(seed), None, 0, 0, 0, 0
MANY = 6000
for _ in range(MANY):
    plain, fence = r.random() < .1, r.random() < .5
    text = "".join(r.choice(PARTS[:33] if not fence else PARTS) + ("" if plain else r.choice(MARKS) + r.choice(CLOSE)) + r.choice(SPACE) for _ in range(r.randint(1, 45)))
    most, bits, i = r.choice((1, 2, 4, 9, 40, len(text))), [], 0
    while i < len(text):
        n = len(text) if most == len(text) else r.randint(0 if most > 1 else 1, most); bits.append(text[i:i + n]); i += n
    if r.random() < .2: bits = bits[:r.randint(1, len(bits))]; stopped += 1
    cut = r.randrange(len(bits)) if r.random() < .25 else None
    wrong = wrong or differs(bits, cut)
    v = voice(); add = v.flow(); [add(x) for x in bits]; spoke += bool(v.out); cuts += cut is not None; fenced += "```" in text
check(f"{MANY} answers by chance (seed {seed}): the same after every bit", not wrong, wrong)
check("and they were worth it: many spoke, were cut off, had code in them, stopped midway", min(spoke, cuts, fenced, stopped) > MANY / 10, (spoke, cuts, fenced, stopped))

# ---- how far back it looks
longest = re._parser.parse(aloud.SHORT.pattern).getwidth()[1]
check("no abbreviation is longer than what is looked at before a full stop", longest <= speech.BACK, (longest, speech.BACK))


# ---- the work, counted and not timed: how many letters are gone through for one answer
def work(n, make, shape):
    text, seen = (shape * (n // len(shape) + 1))[:n], [0, 0]
    class Ends:
        def finditer(self, text, start=0): seen[0] += len(text) - start; return ENDS.finditer(text, start)
    class Short:
        def search(self, text): seen[1] += len(text); return SHORT.search(text)
    ENDS, SHORT = speech.ENDS, aloud.SHORT
    v = voice()
    with patch.object(speech, "ENDS", Ends()), patch.object(aloud, "SHORT", Short()):
        add = make(v)
        for i in range(0, n, 4): add(text[i:i + 4])
    return seen


for name, shape in (("sentences", "The quick brown fox jumps over the lazy dog near the river. "), ("abbreviations only", "Dr. "), ("no end at all", "word "), ("inside a code fence", "``` a. b. c. d. ")):
    small, large = (work(n, speech.LocalVoice.flow, shape) for n in (2000, 16000))
    check(f"{name}: eight times the answer is about eight times the work", sum(large) < 9 * sum(small), (small, large))
    check(f"{name}: and each letter is looked for an end about once", large[0] < 2 * 16000, large)
small, large = (work(n, flow, "One is here. ")[1] for n in (500, 2000))
check("the way it was does not pass that: the count is a real one", large > 30 * small, (small, large))
print(f"{good}/{good + bad}"); sys.exit(bad > 0)
