"""A long text that is typed while it comes must cost the same per letter, however long it gets: what no later letter can change is not read again.
Counted in letters looked at, so a busy PC changes nothing. And it has to read, after every piece, exactly like the same text read from its beginning each time.    python lab/steps_perf_test.py"""
from here import ROOT
import json, random, sys, time, warnings
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import steps

warnings.simplefilter("ignore", SyntaxWarning)            # Python about slashes in made-up nonsense
failed = count = 0
R = random.Random(688)
P = "I looked at the lamp again this morning and it still flickers when the door is closed. Please tell me before noon so that I can confirm it. "


def check(name, ok, more=""):
    global failed, count
    count += 1; failed += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else ascii(more)[:600], flush=True)


def pieces(text, size): return [text[i:i + size] for i in range(0, len(text), size)]


def stream(text, size=4):
    s = steps.Steps()
    for piece in pieces(text, size): s.add(piece)
    s.end(); return s


def looked_at(text):
    """How many letters are read to read this one in pieces of four."""
    names, seen = ("inside", "quoted", "spelled", "settled"), 0
    real = {n: getattr(steps, n) for n in names}
    def counting(work):
        def counted(raw, *more):
            nonlocal seen
            seen += len(raw); return work(raw, *more)
        return counted
    for n in names: setattr(steps, n, counting(real[n]))
    try: stream(text)
    finally:
        for n in names: setattr(steps, n, real[n])
    return seen


def shown(s): return repr([{k: (v.text, v.over, v.bad) if isinstance(v, steps.Flow) else v for k, v in x.items()} for x in s.all]), s.text, s.rest, s.late


def follow(some, cut):
    """What can be seen after every piece, and at the end."""
    s, seen = steps.Steps(), []
    for piece in some: s.add(piece); seen.append(shown(s))
    if cut: s.cut(); seen.append(shown(s))
    s.end(); return seen + [shown(s)]


def slowly(some, cut):
    """The same, and every piece reads all of the text again."""
    real, steps.settled = steps.settled, lambda raw, text: (0, "")
    try: return follow(some, cut)
    finally: steps.settled = real


# ---- the work grows with the text, not with its square ----
for name, body in {"one line": P * 130, "no spaces": "これはとても長い文章です。" * 1300, "an email": "Dear Ada,\n\n" + (P + "\n\n") * 130, "quotes": 'He said "that is fine" and went on.\n' * 500, "code": 'def area(w):\n    if w < 0:\n        raise ValueError("negative")\n    return w\n\n' * 230}.items():
    for form in ("JSON", "short"):
        def written(n):
            text = json.dumps(body[:n], ensure_ascii=False)
            return '{"do":"set","id":5,"value":' + text + "}" if form == "JSON" else "set 5 " + text.replace("\\n", "\n") + "\n"
        each, times = {}, {}
        for n in (4000, 16000):
            text = written(n); began = time.process_time(); s = stream(text); times[n] = round((time.process_time() - began) * 1000, 1)
            check(f"{name}, {form}, {n} letters: what was written is what is read", s.all == [dict(do="set", id=5, value=body[:n])], s.all)
            each[n] = looked_at(text) / n
        print(f"      letters looked at for each one: {each[4000]:.0f} of 4000, {each[16000]:.0f} of 16000; {times} ms")
        check(f"{name}, {form}: four times the text is four times the work", each[16000] < each[4000] * 1.5, each)

# ---- and it reads the same after every piece ----
for name, text in {
    "a path at the beginning": 'type "C:\\new\\file ' + P + "\\new\\file \\n" + P + '"\n',
    "a path in the middle, broken anywhere": 'type "' + P + "C:\\Data\\new\\table " + P + 'C:\\Data\\new"\n',
    "a server at the beginning": 'type "\\\\server\\share ' + P + "\\q \\n" + P + '"\n',
    "words in quotes that were not doubled": 'type "' + P + 'He said "hi there, this is a long one" to me. ' + P + '"\nclick 3\n',
    "a quoted word that is never closed": 'type "' + P + 'a "word ' + P + "\n" + P + '"\nclick 3\n',
    "signs in numbers and halves of them": 'type "' + (P[:60] + "\\u00e9\\ud83d\\udea3 \\ud83d x") * 5 + '"\n',
    "half a sign as it is": 'type "' + P + "\ud83d" + P + "\ud83d\n" + P + '\ud83d"\n',
    "the last quote is forgotten": 'type "' + P + "\n" + P + 'he said "hi"\nclick 3\nclick 7\n',
    "a bracket on its own line that is text": 'type "' + P + "\n{\n\n  one\n}\n" + P + '"\nclick 3\n',
    "a bracket on its own line that begins a step": 'type "' + P + '\n{\n\n  "do": "click", "id": 3}\nclick 7\n',
    "a quote in the middle": 'type "' + P + '6" pipe ' + P + '"\nclick 3\n',
    "slashes at the end of a line": 'type "' + (P + "\\\\\n" + P + "\\\n") * 2 + '"\nclick 3\n',
    "add behind it": '{"do":"set","id":5,"value":"' + P + "\\n" + P + '",\n"add":true}\nclick 3',
}.items():
    bad = [(size, cut) for size in (1, 2, 3, 4, 7, 50, len(text)) for some in (pieces(text, size),) for cut in (False, True) for some in (some[:len(some) * 2 // 3] if cut else some,) if follow(some, cut) != slowly(some, cut)]
    check(name, not bad, bad)

SCRAPS = [*P.split(" ")[:12], " ", " ", " ", "\n", "\n\n", '"', ' "', '\\"', "\\", "\\\\", "\\n", "\\b", "\\u00e9", "\\ud83d", "\\udea3", "\\u00", "C:\\new\\", "\\\\server\\share", "\nclick 5\n", "\n{\n", '"do": "click"', "}", "日本語", "🚣", "\ud83d", P, P]
bad, streamed = [], 0
for _ in range(400):
    text = R.choice(['type "', 'set 5 "', '{"do":"type","text":"', '{"do":"set","id":5,"value":"']) + "".join(R.choice(SCRAPS) for _ in range(R.choice((10, 40, 80)))) + R.choice(['"\nclick 3', '"}\nclick 3', ""])
    some, cut = pieces(text, R.choice((1, 3, 4, 9, 40))), R.random() < .2
    seen = follow(some, cut); streamed += any("over" not in x[0] and "('" in x[0] for x in seen)
    if seen != slowly(some, cut): bad.append((text, len(some[0]), cut))
check("400 made-up ones", not bad, (len(bad), min(bad, key=lambda b: len(b[0])) if bad else ""))
check("many of them were given out while they came", streamed > 100, streamed)

print(f"{count} checks, " + ("all good" if not failed else f"{failed} failed")); sys.exit(bool(failed))
