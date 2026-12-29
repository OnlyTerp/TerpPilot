"""The header scan in Steps.add must not re-read the whole buffer on every chunk of a long step that never switches to streaming.
A streamed long answer (and plain prose, and one with a few quotes inside) must cost the same per letter, and come out as it does in one piece.    python lab/steps_headscan_perf_test.py"""
from here import ROOT
import json, sys, time
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8", errors="replace")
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


def body(kind, n):
    if kind == "answer":
        return " ".join("word%d" % i for i in range(n // 6))
    if kind == "prose":
        return ("The lamp has to be wrapped twice and left at the desk. " * (n // 55 + 1))[:n]
    # a few (fixed count, not growing with n) escaped quotes scattered through a long value
    words = ["word%d" % i for i in range(n // 6)]
    for at in (3, len(words) // 3, 2 * len(words) // 3, len(words) - 3):
        if 0 <= at < len(words):
            words[at] = 'a \\"quoted\\" bit'
    return " ".join(words)


import steps


class Counted:                                   # counts how often a header pattern is dragged across the whole buffer
    hits = 0

    def __init__(self, pat): self.pat = pat

    def search(self, *a, **k):
        Counted.hits += 1; return self.pat.search(*a, **k)

    def __getattr__(self, name): return getattr(self.pat, name)


def scans(text, size=4):
    Counted.hits = 0; read(text, size); return Counted.hits


steps.Steps.POUR, steps.Steps.POUR_JSON = Counted(steps.Steps.POUR), Counted(steps.Steps.POUR_JSON)

for kind in ("answer", "prose", "quotes"):
    times, hits = {}, {}
    for n in NS:
        text = json.dumps(dict(do="answer", say=body(kind, n)))
        check(f"{kind} N~{n}: streamed == one piece", read(text) == one_shot(text))
        times[n], hits[n] = ms(text), scans(text)
    hit_ratio = hits[16000] / hits[4000] if hits[4000] else 0
    print(f"  {kind} ms: " + ", ".join(f"{n}:{times[n]:.2f}" for n in NS)
          + "  header scans: " + ", ".join(f"{n}:{hits[n]}" for n in NS) + f"  (scans 16000/4000={hit_ratio:.2f})", flush=True)
    check(f"{kind}: header scans stay flat, not O(N)", hit_ratio < 2.5, (hits, hit_ratio))
    check(f"{kind}: streamed per-letter time is modest (<100ms at N=16000)", times[16000] < 100, times)

# ---- bad conditions: streamed == one piece in every awkward shape ----
LONG = "word " * 4000
cases = {
    "answer that ends abruptly": '{"do":"answer","say":"' + LONG,                     # no closing quote or brace
    "escaped quotes and a Windows path": '{"do":"answer","say":"a \\"q\\" C:\\\\new\\\\file ' + LONG + '"}',
    "a long type value then an answer": 'type "' + LONG + '"\n{"do":"answer","say":"' + LONG + '"}',
    "an answer then a long type value": '{"do":"answer","say":"' + LONG + '"}\ntype "' + LONG + '"',
    "a 50 KB answer": '{"do":"answer","say":"' + "word " * 10000 + '"}',
}
for name, text in cases.items():
    check(f"{name}: streamed == one piece", read(text) == one_shot(text), (read(text), one_shot(text)))

steps.Steps.POUR, steps.Steps.POUR_JSON = steps.Steps.POUR.pat, steps.Steps.POUR_JSON.pat   # back to the real patterns for the timing below

big = '{"do":"answer","say":"' + "word " * 10000 + '"}'
took = ms(big); check("a 50 KB answer is sub-100ms", took < 100, took); print(f"  50 KB answer: {took:.2f} ms", flush=True)

# ---- the long type/set flow path still activates and streams ----
text = 'type "' + LONG + '"\nclick 3'
s = Steps(); got = [x for i in range(0, len(text), 4) for x in s.add(text[i:i + 4])]
got += s.end()
check("a long type value still streams, same as one piece", got == one_shot(text) and got[0]["do"] == "type", got[:1])
s = Steps()
for i in range(0, len(text), 4):
    s.add(text[i:i + 4])
    if s.flow:
        break
check("steps.flow activates mid-stream for a long type value", s.flow is not None and s.flow["do"] == "type")

print(f"{count} checks, " + ("all good" if not failed else f"{failed} failed")); sys.exit(bool(failed))
