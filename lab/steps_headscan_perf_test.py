"""The header scan in Steps.add must not re-read the whole buffer on every chunk of a long step that never switches to streaming.
A streamed long answer (and plain prose, and one with a few quotes inside) must cost the same per letter and come out as it does in one piece.    python lab/steps_headscan_perf_test.py"""
from here import ROOT
import json, sys, time
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import steps
from steps import Steps

failed = count = 0


def check(name, ok, more=""):
    global failed, count
    count += 1; failed += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else ascii(more)[:400], flush=True)


def read(text, size=4):
    s = Steps()
    out = [x for i in range(0, len(text), size) for x in s.add(text[i:i + size])]
    return out + s.end()


def one_shot(text):
    s = Steps(); return s.add(text) + s.end()


def ms(text, size=4):
    began = time.process_time(); read(text, size); return (time.process_time() - began) * 1000


NS = (2000, 4000, 8000, 16000)
FILLER = "the lamp has to be wrapped twice and left at the desk "


def value(n, quotes=0):
    """A say-value of exactly n characters, with a fixed, small number of quotes in it (not growing with n)."""
    buf = list((FILLER * (n // len(FILLER) + 1))[:n])
    for k in range(quotes):
        buf[(k + 1) * n // (quotes + 1)] = '"'
    return "".join(buf)


def answer(n, quotes=0):
    return json.dumps(dict(do="answer", say=value(n, quotes)))


# ---- the search is not dragged across the buffer every chunk (counted with a throwaway wrapper, removed before any equality check) ----
class Counting:
    hits = 0

    def __init__(self, pat): self.pat = pat

    def search(self, *a, **k):
        Counting.hits += 1; return self.pat.search(*a, **k)


def scans(text, size=4):
    real_p, real_j = Steps.POUR, Steps.POUR_JSON
    Steps.POUR, Steps.POUR_JSON, Counting.hits = Counting(real_p), Counting(real_j), 0
    try:
        read(text, size)
    finally:
        Steps.POUR, Steps.POUR_JSON = real_p, real_j     # real patterns back before anything checks semantics
    return Counting.hits


for kind, quotes in (("answer", 0), ("prose", 0), ("few quotes", 3)):
    sizes = {n: len(value(n, quotes)) for n in NS}
    times, hits = {}, {}
    for n in NS:
        text = answer(n, quotes)
        check(f"{kind} say={sizes[n]} chars: streamed == one piece", read(text) == one_shot(text), (read(text)[:1], one_shot(text)[:1]))
        times[n], hits[n] = ms(text), scans(text)
    t_ratio = times[16000] / times[4000] if times[4000] else 0
    per_char = (times[16000] / 16000) / (times[4000] / 4000) if times[4000] else 0      # flat => ~1, the old O(N^2) => ~4
    h_ratio = hits[16000] / hits[4000] if hits[4000] else 0
    print(f"  {kind}: say chars " + ", ".join(f"{n}:{sizes[n]}" for n in NS)
          + " | ms " + ", ".join(f"{n}:{times[n]:.2f}" for n in NS) + f" (16000/4000={t_ratio:.2f})"
          + " | header scans " + ", ".join(f"{n}:{hits[n]}" for n in NS) + f" (16000/4000={h_ratio:.2f})"
          + f" | per-char time 16000/4000={per_char:.2f}", flush=True)
    check(f"{kind}: header scans stay flat, not O(N)", h_ratio < 2.5, hits)
    check(f"{kind}: per-letter time stays flat, not O(N^2)", per_char < 2.0, times)

# ---- awkward shapes: streamed == one piece in every one ----
LONG = value(20000)
cases = {
    "answer that ends abruptly": '{"do":"answer","say":"' + LONG,                     # no closing quote or brace
    "escaped quotes and a Windows path": json.dumps(dict(do="answer", say='a "q" C:\\new\\file ' + LONG)),
    "a long type value then an answer": 'type "' + LONG + '"\n{"do":"answer","say":"' + LONG + '"}',
    "an answer then a long type value": '{"do":"answer","say":"' + LONG + '"}\ntype "' + LONG + '"',
    "a 50 KB answer": answer(50000),
}
for name, text in cases.items():
    check(f"{name}: streamed == one piece", read(text) == one_shot(text))

# ---- the long type/set flow path still activates and streams ----
def activates(text):
    s = Steps()
    for i in range(0, len(text), 4):
        s.add(text[i:i + 4])
        if s.flow:
            return True
    return False

for name, step in (
    ("type", dict(do="type", text=LONG)),
    ("json set", dict(do="set", id=5, value=LONG)),
    ("json set with add", dict(do="set", id=5, value=LONG, add=True)),
):
    for form in (json.dumps(step),) if step["do"] != "type" else (json.dumps(step), 'type "' + LONG + '"'):
        text = form + "\nclick 3"
        got = read(text)
        check(f"{name}: flow activates mid-stream", activates(form))
        check(f"{name}: streamed == one piece and the step is right", got == one_shot(text) and got[0] == step and got[1] == dict(do="click", id=3), got[:1])

# the short "add" form: set the box and keep what is there
text = 'add 5 "' + LONG + '"\nclick 3'
got = read(text)
check("add short form: flow activates mid-stream", activates('add 5 "' + LONG + '"'))
check("add short form: streamed == one piece and value/add are right",
      got == one_shot(text) and got[0] == dict(do="set", id=5, value=LONG, add=True) and got[1] == dict(do="click", id=3), got[:1])

print(f"{count} checks, " + ("all good" if not failed else f"{failed} failed")); sys.exit(bool(failed))
