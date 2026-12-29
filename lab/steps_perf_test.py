"""The long text that streams in must cost the same per letter, however small the pieces: a straight line, not a curve.
Before, every chunk reread the whole buffer to find the closing quote: O(N^2). Now each chunk reads only what is new."""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "elsewhere"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import steps

NS = (2000, 4000, 8000, 16000)
CHUNK = 4
good = True


def check(name, ok, *why):
    global good
    good = good and ok
    print(("PASS " if ok else "FAIL ") + name, *why if not ok else ())


def stream(body, chunk=CHUNK):
    s = steps.Steps()
    for i in range(0, len(body), chunk):
        s.add(body[i:i + chunk])
    s.end()
    return s


def oneshot(body):
    s = steps.Steps()
    s.add(body)
    s.end()
    return s


def value(s):
    step = s.all[0]
    return step["text"] if step["do"] == "type" else step["value"]


def timed(body):
    best = min((lambda: (t := time.perf_counter(), stream(body), (time.perf_counter() - t) * 1000)[-1])() for _ in range(3))
    return best


def run_table(make, label):
    print(f"\n{label}:  N      ms   ms/Kchar")
    times = {}
    for n in NS:
        body = make(n)
        times[n] = timed(body)
        print(f"        {n:6d}  {times[n]:6.2f}  {times[n] / n * 1000:7.4f}")
        # the stream reads the same as all of it at once
        check(f"{label} n={n} streamed == one-shot", value(stream(body)) == value(oneshot(body)), n)
    # per-letter cost does not grow with N: linear is ~1, the old O(N^2) was ~4
    per = (times[16000] / 16000) / (times[4000] / 4000)
    check(f"{label} per-char cost flat (ratio {per:.2f} < 2.5)", per < 2.5)
    return times


run_table(lambda n: '{"do":"type","text":"' + "x" * n + '"}', "type")
run_table(lambda n: '{"do":"type","text":"' + "a word here " * (n // 12) + '"}', "type-prose")
run_table(lambda n: '{"do":"set","id":5,"value":"' + "y" * n + '"}', "set")

# ---- bad conditions: correctness under broken/odd streams, and that huge stays cheap ----
broken = '{"do":"type","text":"' + "x" * 4000
s = stream(broken)  # end() with no closing quote: the stream just stopped
check("stream that stops mid-text keeps what came, no error", value(s) == "x" * 4000, len(value(s)))

s = steps.Steps()
for i in range(0, len(broken), CHUNK):
    s.add(broken[i:i + CHUNK])
s.cut()  # the answer broke off
check("cut() mid-text leaves no live flow", s.flow is None)

for name, body in [
    ("many escaped quotes", '{"do":"type","text":"' + 'he said \\"hi\\" ' * 600 + '"}'),
    ("windows path value", '{"do":"set","id":5,"value":"C:\\\\new\\\\file"}'),
    ("multiline text", '{"do":"type","text":"' + "line one\\nline two\\n" * 300 + '"}'),
]:
    check(name + " streamed == one-shot", value(stream(body)) == value(oneshot(body)))

# a surrogate split across chunks (the \ud83d / \udea3 halves land in different pieces)
s = steps.Steps()
s.add('{"do":"type","text":"start ')
s.add("\\ud83d")
mid = value(s) if s.flow else None
s.add("\\udea3")
s.add(' end"}')
s.end()
check("emoji split across chunks", value(s) == "start 🚣 end", value(s))

# a huge text stays well under 100ms
body = '{"do":"type","text":"' + "x" * 50000 + '"}'
ms = timed(body)
check(f"50 KB streamed in {ms:.1f}ms (< 100ms)", ms < 100)
check("50 KB streamed == one-shot", value(stream(body)) == value(oneshot(body)))

print()
print("all good" if good else "SOMETHING FAILED")
sys.exit(0 if good else 1)
