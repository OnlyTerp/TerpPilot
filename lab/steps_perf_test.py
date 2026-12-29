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


def forced(body, chunk=CHUNK):
    """The same stream, but never allowed the pure fast path: every chunk goes through inside() as before."""
    s = steps.Steps()
    for i in range(0, len(body), chunk):
        s.add(body[i:i + chunk])
        s.pure = False
    s.pure = False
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
s.add("\\udea3")
s.add(' end"}')
s.end()
check("emoji split across chunks", value(s) == "start 🚣 end", value(s))

# a LITERAL (not escaped) lone surrogate split across chunks: the fast path must trim the trailing high half exactly as inside() does.
# the text must clear Flow.LONG so a flow is actually running.
PFX = "please type out this long message slowly, letter by letter: "
lit = '{"do":"type","text":"' + PFX + chr(0xD83D)
s = steps.Steps()
for i in range(0, len(lit), CHUNK):
    s.add(lit[i:i + CHUNK])
held = s.flow["text"].text                          # mid-stream, the lone high surrogate is held back
s.add(chr(0xDEA3) + ' end"}')
s.end()
check("literal surrogate split: pure path matches inside()", value(s) == value(forced(lit + chr(0xDEA3) + ' end"}')), value(s))
check("literal lone high surrogate held back mid-stream", held == PFX)

# an abrupt end right on the lone high surrogate: end() must trim it, same as the unpatched inside()
abrupt = '{"do":"type","text":"' + PFX + chr(0xD83D)
check("abrupt end on lone high surrogate trims it", value(stream(abrupt)) == value(forced(abrupt)) == PFX, value(stream(abrupt)))

# a huge text stays linear and cheap
body = '{"do":"type","text":"' + "x" * 50000 + '"}'
print(f"\n50 KB streamed in {timed(body):.1f}ms")
check("50 KB streamed == one-shot", value(stream(body)) == value(oneshot(body)))

print()
print("all good" if good else "SOMETHING FAILED")
sys.exit(0 if good else 1)
