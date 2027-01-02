"""Dictation on a PC that reads more slowly than he speaks: does the text come soon after he lets go, and is it the same text?

    python lab/behind_test.py        no sound, no model, no window: a pretend listener that takes as long as it is told, and a pretend clock
"""
import heapq, os, queue, sys
from pathlib import Path
from types import SimpleNamespace as Fake
HERE = Path(__file__).resolve().parent; os.environ["TERPPILOT_LAB"] = "1"
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import dictate, spelling, tongue

good, FRAME = [], dictate.FRAME / dictate.RATE
def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else seen, flush=True)


class Clock:
    """It goes on only when somebody waits, so a minute of talk takes no time, and comes out the same every time."""
    def __init__(self): self.now, self.todo = 100.0, []
    def at(self, when, what): heapq.heappush(self.todo, (when, len(self.todo), what))
    def sleep(self, n):
        end = self.now + n
        while self.todo and self.todo[0][0] <= end: self.now, _, what = heapq.heappop(self.todo); what()
        self.now = end
    def time(self): return self.now
    perf_counter = monotonic = time


class Microphone:
    """A frame every 32 ms, whether somebody listens or not."""
    def __init__(self, clock, sound): self.clock, self.sound, self.begun, self.n = clock, sound, clock.now, 0
    def qsize(self): return min(int((self.clock.now - self.begun) / FRAME + 1e-6), len(self.sound) // dictate.FRAME) - self.n
    def empty(self): return not self.qsize()
    def get(self, timeout):
        if self.empty(): self.clock.sleep(min(timeout, self.begun + (self.n + 1) * FRAME - self.clock.now + 1e-5))
        if self.empty(): raise queue.Empty
        self.n += 1; return self.sound[(self.n - 1) * dictate.FRAME:self.n * dictate.FRAME]


def spoken(script):
    """The sound of it. A number is a pause; each word has its place in the script on its first sample, and that is all the pretend listener goes by."""
    out = [np.zeros(8 * dictate.FRAME, np.float32)]
    for i, w in enumerate(script):
        x = np.zeros(round(w / FRAME) * dictate.FRAME if isinstance(w, float) else 11 * dictate.FRAME, np.float32)
        if not isinstance(w, float): x[:8 * dictate.FRAME:2], x[0] = .1, .3 + i / 4096
        out.append(x)
    return np.concatenate(out)


class Box:
    """A plain box that can be read."""
    page, reads, many, at_once, style, displaced, whole, typed, sent, inner = False, True, True, True, "plain", False, "", "", None, False
    def __init__(self, s, where=None): self.window, Box.last = Fake(at=dict(window_id=1)), self
    def here(self, s): return True
    def password(self): return False
    def shows(self): return True
    def fit(self, text, held=None, whole=True): return text
    def show(self, text, said=""): self.typed = text; return True


def told(script, cost, key=True, stop=None, keep=None, lang="en"):
    """He says all of it at the usual speed and lets go. What came of it, and when. cost: seconds for each reading. stop: he stops it after so many seconds. keep: seconds that he still holds the key."""
    clock, sound, reads, shown, kept, was = Clock(), spoken(script), [], [], [], (dictate.time, dictate.hear, dictate.Box, spelling.time, dictate.lastsaid.keep)
    def hear(model, x):
        at = clock.now; clock.sleep(cost); said = " ".join(script[round((float(v) - .3) * 4096)] for v in x[x > .2]); reads.append((at, clock.now, len(x) / dictate.RATE))
        return said[:1].upper() + said[1:] + "." * (said[-1:] not in ("", ".", "?"))          # a listener ends each reading with a full stop, so one that was cut elsewhere can be seen
    s = Fake(desktop=Fake(front=1, behind=None, since=0), push=lambda **m: None, log=lambda *a, **k: print("LOG", k), pending=None, changed=None, moved=0, host=None, dictated=lambda *a: ends.append(clock.now)); ends = []
    dictate.time, dictate.hear, dictate.Box, spelling.time, dictate.lastsaid.keep = clock, hear, Box, clock, lambda text, lost=False: kept.append(text) or True
    tongue.pick, tongue.code = lang, "en" if lang == "any" else lang
    try:
        d = dictate.Dictation(s); d.on, d.key, d.model, d.where, d.copied = True, key, Fake(), 1, lambda *a, **k: ""; first = d.show
        def show(text, whole=False, back=False): shown.append((clock.now, text)); first(text, whole, back)
        let = clock.now + len(sound) / dictate.RATE + .1 + (keep or 0); d.show, d.sound = show, Microphone(clock, np.concatenate((sound, np.zeros(200 * dictate.RATE, np.float32))))
        clock.at(let, d.end)
        def halt(): d.on = False; d.remember(True)
        if stop: clock.at(clock.now + stop, halt)
        d.follow()
    finally:
        dictate.time, dictate.hear, dictate.Box, spelling.time, dictate.lastsaid.keep = was; tongue.pick = tongue.code = "en"
    return Fake(text=d.text, wait=ends[0] - let if ends else None, reads=reads, shown=shown, kept=kept, let=let, box=Box.last.typed if not key else "")


WORDS = "the paper is thick and we take two boxes of it before noon because she asked him for more when they met at the lake".split()
def talk(n, size=7, pause=.5):
    """So many sentences, no two alike, with a breath between them."""
    out = []
    for i in range(n): k = size + i % 4; out += [WORDS[(i * 5 + j) % len(WORDS)] for j in range(k - 1)] + [f"number{i}.", pause]
    return out[:-1]
def said(text): return " ".join(text.split())
REST = sum(([WORDS[(i * 5 + j) % 23] for j in range(k - 1)] + [f"number{i}.", pause] for i, (k, pause) in enumerate([(8, .4), (4, .4), (8, .4), (3, 1.2), (8, .4), (8, 1.2), (4, .4), (2, 3.4), (6, .4)])), [])[:-1]          # the last one begins with "for", so it is no sentence of its own


def delay():
    for cost in (2, 3): r = told(talk(16), cost); check(f"a minute of talk, {cost} s for each reading: he waits for three of them at most", r.wait <= 3 * cost + .2, round(r.wait, 1))
    r = told(talk(16), 2, key=False); check("and the same when he only tapped the key", r.wait <= 6.2, round(r.wait, 1))
    fast = told(talk(8), .1); gaps = [b - a for (a, _), (b, _) in zip(fast.shown, fast.shown[1:])]
    check("a PC that keeps up looks as often as ever while he speaks", len(fast.reads) > 50 and max(gaps) < 1.5, (len(fast.reads), max(gaps)))
    def looks(cost): r = told([*WORDS, *WORDS, *WORDS], cost); at = [t for t, _ in r.shown if t < r.let]; return [round(b - a, 1) for a, b in zip(at, at[1:])]
    check("a slow one still shows something now and then when he takes no breath", len(looks(2)) > 1 and 5.9 < min(looks(2)) and max(looks(2)) < 7, looks(2)); check("one that is not so slow looks as often as ever", max(looks(1.4)) < 3.7, looks(1.4))
    r = told([*WORDS * 5], 2); check("no breath for long: the pause between two looks does not make the sound longer that is read in one go", max(n for *_, n in r.reads) < 30, [round(n, 1) for *_, n in r.reads])
    r = told([*talk(2, 5), .4, "and", "you?"], 4, keep=30); check("he is silent and still holds the key: all of it is shown, without waiting for more", any(t < r.let - 8 and x.endswith("and you?") for t, x in r.shown), r.shown)


def same():
    for name, script, want in (
            ("scratch that", [*talk(3), .5, "we", "need", "no", "more.", 1.0, "scratch", "that.", .5, "call", "me."], None),
            ("new line", ["dear", "Anna.", .5, "new", "line.", .5, "the", "boxes", "are", "here.", .4, "new", "paragraph.", .4, "see", "you."], "Dear Anna.\nthe boxes are here.\n\nSee you."),
            ("a correction behind a breath", ["let", "us", "meet", "on", "Tuesday.", .4, "no,", "make", "that", "Thursday."], "Let us meet on Thursday."),
            ("a number that he wants as digits, behind a sentence", [*talk(3), .5, "type", "twelve", "dollars", "as", "numbers.", .8, "and", "bring", "it."], None),
            ("one word", ["yes."], "Yes."), ("short pieces, one after the other", sum(([w, "it", .4] for w in ("take", "move", "send", "read", "keep")), [])[:-1], "Take it move it send it read it keep it."),
            ("eighteen seconds and more: two halves", talk(12, 5, .4), None), ("a long rest between two sentences", [*talk(2, 5), 3.5, *talk(2, 6)], None), ("a long rest right behind the two halves", REST, None)):
        for key in (True, False):
            every = [told(script, cost, key) for cost in (.1, .3, 1, 2, 4)]; texts = {r.text for r in every}
            check(f"{name}, {'held' if key else 'tapped'}: the same text at every speed", len(texts) == 1 and want in (None, *texts), texts); key or check(f"{name}: and it stands in the box", all(r.box == r.text for r in every), [r.box for r in every])
    r = told(["we", "meet", "at", "the", "old", "station.", .5, "type", "twelve", "dollars", "as", "numbers."], .1); check("a number that he wants as digits: the sentence before it stays", r.text == "We meet at the old station. $12", r.text)
    check("he taps it off by saying stop, far behind", told([*talk(6), .6, "stop."], 3, False).text == told([*talk(6), .6, "stop."], .1, False).text)
    long = [*talk(3, 4, .4), .4, *WORDS * 5]; r = told(long, 2); check("no breath for half a minute behind some that wait: no word twice, none lost", sorted(said(r.text).lower().replace(".", "").split()) == sorted(w.lower().replace(".", "") for w in long if not isinstance(w, float)), r.text)
    r = told([*talk(3), .4, "take", "it", .4, *WORDS], 4, stop=21); check("stopped far behind: what was read of it is kept", r.kept and "number0" in r.kept[0], r.kept)


def put_off():
    """When is reading together put off? Only while more than three seconds of sound wait, and only where nothing hangs on it."""
    def after(sizes=(5, 4), waits=94, lang="en", heard="One more thing.", **more):
        """The readings, and how many pieces wait then."""
        d, got = dictate.Dictation(Fake(pending=None, moved=0, desktop=Fake(front=1), push=lambda **m: None, log=lambda *a, **k: None)), []; d.on, d.key, d.where, d.raw = True, True, 1, "One thing."; vars(d).update(more)
        d.heard, d.cur = lambda x: got.append(round(len(x) / dictate.RATE)) or heard, [[30 + i, np.zeros(n * dictate.RATE, np.float32)] for i, n in enumerate(sizes)]
        for _ in range(waits): d.sound.put(0)
        tongue.pick = lang
        try: d.breath(40)
        finally: tongue.pick = "en"
        return got, getattr(d, "owed", None)
    check("far behind: it waits", after() == ([], 2), after()); check("a short piece is still read alone, it may be a command", after((5, 2)) == ([2], 2), after((5, 2)))
    check("three seconds or less wait: read at once", after(waits=93) == ([9], 0), after(waits=93)); check("tapped, with a box: it waits", after(key=False, box=Box(None)) == ([], 2))
    check("tapped, and no box yet: read at once, for it may be an order", after(key=False)[0] == [9], after(key=False)); check("another window came up: read at once", after(key=False, box=Box(None), wrong=dictate.AWAY)[0] == [9]); check("any language: read at once", after(lang="any") == ([9], 0), after(lang="any"))
    check("a half that was read alone a moment ago is not read again", after((17, 2)) == ([2, 17], 0), after((17, 2))); check("but in any language it is, for its vote", after((17, 2), lang="any") == ([2, 17, 2], 0), after((17, 2), lang="any"))


def owed():
    """Whoever needs the words gets them with what was put off."""
    def d_with(**box):
        d = dictate.Dictation(Fake(pending=None, desktop=Fake(front=1), push=lambda **m: None, log=lambda *a, **k: None)); d.on, d.key, d.box = True, False, Box(None); d.where = 1; d.heard = lambda x: {10: "One thing is here.", 30: "One thing is here and another."}[len(x)]
        d.cur, d.raw, d.text, d.owed = [[0, np.zeros(10, np.float32)], [9, np.zeros(20, np.float32)]], "One thing is here.", "One thing is here.", 2; return d
    want = "One thing is here and another."
    d = d_with(); d.settle(); check("settled", (d.old, d.owed) == (want, 0), d.old)
    d = d_with(); d.show(d.text, True); check("shown", d.box.typed == want, d.box.typed)
    d = d_with(); d.cur.append([99, np.zeros(5, np.float32)]); d.rested(99); check("a long rest behind it", d.text == want, d.text)
    d = d_with(); d.owed = 0; d.cur.pop(); check("nothing was put off: nothing is read", (d.settle(), d.old)[1] == "One thing is here.", d.old)
    d = d_with(); d.refused = "Not into a password box"; d.settle(); check("refused: it is never read", (d.owed, d.cur, d.old) == (0, [], ""), (d.owed, d.old))
    d = d_with(); d.s.dictated, d.heard = lambda *a: None, lambda x: "Bullet point milk and bread, bullet point some eggs, scratch that."; d.raw = d.text = "Bullet point milk and bread."; d.finish(); check("the end: he took the last item back, and no empty one is left", d.text == "- Milk and bread", d.text)
    d = d_with(); d.heard = lambda x: "Esta es una" if len(x) == 30 else "Esta es"; tongue.code = "es"; got = d.command("Nueva línea."); tongue.code = "en"; check("the words before a line break in another language", not got, d.old)


def date_bound():
    import datetime, knobs
    cur, focus, fields = [datetime.date(2026, 6, 15)], [0], ("y", "m", "d")
    lo, hi = datetime.date(2020, 1, 1), datetime.date(2026, 6, 15)
    was = (knobs.text_of, knobs.press, knobs.rect, knobs.tap)
    def text_of(hwnd): return cur[0].strftime("%Y-%m-%d")
    def press(hwnd, code):
        if code == knobs.RIGHT: focus[0] = (focus[0] + 1) % 3; return
        delta = 1 if code == knobs.UP else -1 if code == knobs.DOWN else 0
        if not delta: return
        d, f = cur[0], fields[focus[0]]
        if f == "y": nxt = d.replace(year=d.year + delta)
        elif f == "m":
            m = d.month + delta
            if not 1 <= m <= 12: return
            nxt = d.replace(month=m)
        else:
            day = d.day + delta
            if not 1 <= day <= 28: return
            nxt = d.replace(day=day)
        if lo <= nxt <= hi: cur[0] = nxt
    knobs.text_of, knobs.press, knobs.rect, knobs.tap = text_of, press, lambda h: (0, 0, 100, 20), lambda *a: None
    try:
        try: knobs.date(1, "2020-04-10"); ok = cur[0] == datetime.date(2020, 4, 10)
        except Exception as e: ok = False; cur[0] = str(e)
    finally:
        knobs.text_of, knobs.press, knobs.rect, knobs.tap = was
    check("date picker at maximum bound can step down to an earlier date", ok, cur[0])


if __name__ == "__main__":
    delay(); same(); put_off(); owed(); date_bound(); print(f"{sum(good)} of {len(good)}"); os._exit(not all(good))
