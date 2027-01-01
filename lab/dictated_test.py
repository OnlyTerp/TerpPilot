"""He dictates and goes on using his PC: he types, clicks and marks things while the words go in, and the page answers late. Thousands of such stories, on a made-up clock and in made-up boxes that know
who wrote each letter. No letter of his may be gone or changed, no word he said may be lost or stand there twice, and what is typed goes where his cursor was. No window, no microphone, no model.

    python lab/dictated_test.py                   the same stories each time
    python lab/dictated_test.py look 60 7         a minute of others, from 7 on
    python lab/dictated_test.py tell 1234         one of them, step by step
"""
from here import LAB, ROOT
import random, re, sys, time
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import dictate, lastsaid, undo
import joins_test as boxes

SAID = "lamp harbour copper violin ticket garden winter pocket candle bridge silver button orange ladder island mirror castle pepper rocket saddle tunnel velvet walnut yellow basket camera donkey engine forest guitar hammer insect jacket kettle lemon magnet needle oyster parrot quarry".split()
MINE = ("", "Dear Sam, ", "I think we ", "first line\nsecond line", "a note. ", "alpha beta gamma", "one, two\n\nthree ")


class Clock:
    """Time only passes when somebody waits, and a little with each look."""
    def __init__(c): c.now, c.story = 1000.0, None
    def perf_counter(c): c.now += .00002; return c.now
    def sleep(c, s): c.now += max(s, .0001)
    monotonic = time = perf_counter
    def __getattr__(c, name): return getattr(time, name)


clock = Clock()


class Quiet:
    """Threads that only watch are not begun here: the story does their looks itself."""
    def __init__(q, *a, **k): pass
    def start(q): pass
    def join(q, *a): pass
    def is_alive(q): return False


class Threads:
    import threading
    RLock, Lock, Event, Thread, Timer = threading.RLock, threading.Lock, threading.Event, Quiet, Quiet


class Box(boxes.Page):
    """A box in a page. who: who wrote each letter, "was" before it began, "his" since, "ours"."""
    def __init__(b, story, name, text, many, late):
        super().__init__("|", many=many); b.story, b.name, b.at, b.late = story, name, dict(window_id=story.window), late
        b.hwnd = None; b.marked = 0; b.text, b.who, b.hurt, b.seen, b.stray = text, ["was"] * len(text), [], [], []
        b.a = b.b = len(text)
        b.el = El(b); b.row = dict(id=1, role="Edit", el=b.el)

    # what a page shows is a moment behind what is in it
    def shown_now(b):
        if not b.late: return b.text, b.a, b.b
        b.seen.append((clock.now, b.text, b.a, b.b)); old = [x for x in b.seen if x[0] <= clock.now - b.late]
        if old: b.seen = b.seen[len(old) - 1:]
        return b.seen[0][1:]
    def looked(b): b.story.his_turn("look")
    DocumentRange = property(lambda b: Span(b, 0, len(b.shown_now()[0])))
    def GetSelection(b):
        b.looked(); t, x, y = b.shown_now(); return Fake(Length=1, GetElement=lambda _: Span(b, x, y))
    def note(b):
        if b.late: b.seen.append((clock.now, b.text, b.a, b.b))
    def mark(b, a, z, his=False):
        b.a, b.b = a, z; b.note()
        if his: at = b.story.d.box; b.marked = (id(b), b.story.did.count("goes")) if at and at.window is b else 0       # what is marked before its first word there is what he wants to have replaced
    def put(b, text, who="ours"):
        if b.most is not None and who == "ours": text = text[:max(0, b.most - len(b.text) + b.b - b.a)]
        gone = b.who[b.a:b.b]
        if who == "ours" and b.marked and b.marked == (id(b), b.story.did.count("goes")) and any(x != "ours" for x in gone): b.hurt.append(b.text[b.a:b.b])
        b.text = b.text[:b.a] + text + b.text[b.b:]; b.who[b.a:b.b] = [who] * len(text); b.a = b.b = b.a + len(text); b.note()
    def chars(b, text, direct, stay, between):
        for i, x in enumerate(text):
            b.story.his_turn("letter"); b.sure(between if i else stay)
            on = b.story.on; on.put(x)
            if on is not b: on.stray.append(x)
    def sure(b, look):
        """Between the last look and the letter there is no time for him to do anything."""
        b.story.busy = True
        try: look()
        finally: b.story.busy = False
    def chord(b, name, stay): b.story.his_turn("letter"); b.sure(stay); b.story.on.put("\n")
    def key(b, name, stay=None):
        b.story.his_turn("letter")
        if stay: b.sure(stay)
        on = b.story.on
        if on.a == on.b: on.a = max(0, on.a - 1)
        on.put("")
    def write(b, text, many, send=None, **kw):
        if send: return send(text)
        for x in text: b.story.his_turn("letter"); b.story.on.put(x)


class Usual(Box):
    """An edit box of a usual program. It has no page around it, and is asked and told by messages of Windows."""
    def __init__(b, story, name, text, many, late): super().__init__(story, name, text.replace("\n", " "), False, 0); b.hwnd = 70 + len(story.boxes); b.el = b.row = None
    def __getattribute__(b, name):
        if name == "tap": raise AttributeError(name)
        return object.__getattribute__(b, name)
    def message(b, kind, x, y, out):
        if kind != 0xC2: b.story.his_turn("letter")          # between the last look and the words there is no time for him to do anything
        size, c = len(b.text), dictate.c
        if kind == 0xB0: c.c_uint.from_address(x).value, c.c_uint.from_address(y).value = b.a, b.b
        elif kind == 0xB1: at = sorted(size if z < 0 or z > size else z for z in (x, y)); b.mark(*at)
        elif kind == 0xC2: b.put(c.wstring_at(y))
        b.story.hold = 3 if kind == 0xC2 else max(0, b.story.hold - 1)          # a letter of his in this very instant counts as one of the program's when the box is full. Nobody can tell
        out._obj.value = size if kind == 0xE else 0; return 1


class El:
    CurrentIsPassword, CurrentName, CurrentAriaRole = False, "", ""
    def __init__(e, b): e.b = b
    CurrentHasKeyboardFocus = property(lambda e: e.b.story.on is e.b)
    def GetCurrentPattern(e, _): return Fake(QueryInterface=lambda _: e.b)


class Span(boxes.Range):
    def Clone(r): return Span(r.box, r.a, r.b)
    def GetText(r, most): t = r.box.shown_now()[0][r.a:r.b]; return t if most < 0 else t[:most]
    def Select(r): r.box.looked(); r.box.mark(r.a, r.b)


class Story:
    now = None
    hand = 0                                    # how often he has pressed something
    def __init__(s, seed, tell=False):
        r = s.r = random.Random(seed); s.tell, s.log, s.window, s.turns, s.hold = tell, [], 1, 0, 0
        late = r.choice((0, 0, .005, .03))
        s.boxes = []; usual = r.random() < .3
        for name in ("first", "second"): s.boxes.append((Usual if usual else Box)(s, name, r.choice(MINE), r.random() < .8, late))
        s.on = s.boxes[0]; b = s.on
        if r.random() < .4: s.boxes[1].at = dict(window_id=2)          # the other one is in a window of its own
        if r.random() < .1: b.most = len(b.text) + r.randint(0, 60)     # and some take only so many letters
        b.a = b.b = r.choice((len(b.text), len(b.text), r.randint(0, len(b.text))))
        if r.random() < .15 and len(b.text) > 4: b.a = r.randint(0, len(b.text) - 3); b.b = b.a + 3
        s.busy, s.split, s.up, s.key = False, [], False, r.random() < .2 and not usual
        # when he does something: at which of the program's own looks and letters
        s.acts = sorted(r.sample(range(1, 260), r.choice((0, 1, 1, 2, 3)))); s.did = []
    def say(s, *what):
        s.log.append(what)
        if s.tell: print(f"  {clock.now - 1000:7.3f}", *what, "    ", " / ".join(b.text[:b.a] + "|" + b.text[b.a:b.b] + "|" * (b.a != b.b) + b.text[b.b:] for b in s.boxes).replace("\n", "\\n"))
    def his_turn(s, where):
        s.turns += 1
        if s.busy or not s.acts or s.turns < s.acts[0]: return
        s.acts.pop(0); s.act()
    def act(s):
        s.busy, r, b = True, s.r, s.on; Story.hand += 1
        what = r.choice(("types", "types", "clicks", "marks", "goes", "moves"))
        if s.up: s.up, s.sess.desktop.front = False, b.at["window_id"]; what = "goes back"          # he sees to the window that came up, and shuts it
        elif r.random() < .1: s.up, s.sess.desktop.front, what = True, 3, "a window comes up"
        if s.hold and what == "types": what = "marks"
        if what == "types":
            word = r.choice(("X", "QQ", "Z ", " W"))
            if b.a != b.b: b.a = b.b                # he does not type over anything here
            for x in word: b.put(x, "his")
        elif what == "clicks": at = r.randint(0, len(b.text)); b.mark(at, at)
        elif what == "moves": at = max(0, b.a - 1); b.mark(at, at)
        elif what == "marks" and len(b.text) > 2: x = r.randint(0, len(b.text) - 2); x -= x > 0 and x == b.a; b.mark(x, x + 2, True)
        elif what == "goes": s.on = s.boxes[s.boxes.index(b) ^ 1]; s.sess.desktop.front = s.on.at["window_id"]
        if b.who[b.a - 1:b.a + 1] == ["ours"] * 2 and b.a and what != "goes":           # he went into the middle of a word that was typed here, so what comes next divides it
            s.split += [re.search(r"[a-z]*$", b.text[:b.a].lower())[0] + re.match(r"[a-z]*", b.text[b.a:].lower())[0]]
        if what == "types":                     # the same when he wrote in the middle of one
            ours = lambda his: re.findall(r"[a-z]+", "".join(x if w == "ours" else his if w == "his" else " " for x, w in zip(b.text, b.who)).lower())
            s.split += [w for w in ours("") if w not in ours(" ")]
        s.did.append(what); s.say("he", what); s.busy = False

    def tells(s):
        """What he says: sentences of words that come only once, with the first, unsure readings of some of them."""
        r, words = s.r, SAID[:]; r.shuffle(words); s.said, s.wrong_first = [], {}
        for _ in range(r.randint(1, 4)):
            n = r.randint(1, 6); mine, words = words[:n], words[n:]; s.said += mine
            text = " ".join(mine).capitalize() + r.choice((".", ".", "?", ","))
            early = [" ".join(mine[:k] + [mine[k][:r.randint(1, 4)] + r.choice(("", "", "um"))] * (r.random() < .4)).capitalize() for k in range(1, n) if r.random() < .5]          # and some words are only half heard, or wrong at first
            s.wrong_first.update((w, w[:k] + "um") for w in mine for k in range(1, 5) if any(x.lower().endswith(w[:k] + "um") for x in early))          # the one that stands there wrong when he goes away stays, and he is told
            yield early, text
            s.said_before = s.said_before * (s.last == ",") + mine; s.last = text[-1]         # up to a comma it is one sentence

    def watch(s):
        """What the program looks at some thirty times a second: which window is he in? One that came up by itself counts for nothing."""
        d, now = s.d, s.on.at["window_id"]
        if not s.up and d.where != now: d.before_that, d.where = d.where, now
        d.again()

    def run(s):
        lastsaid.said.clear(); sess, d = boxes.call(s.boxes[0], on=False); s.sess, s.d = sess, d
        sess.desktop.current = lambda: s.on; sess.desktop.known = lambda h: next((b for b in (s.on, *s.boxes) if b.at["window_id"] == h), None); sess.desktop.front = 1
        d.finish = type(d).finish.__get__(d); d.start(key=s.key); s.key and d.look()
        s.say("it begins, late", s.on.late, "with the key" * s.key, type(s.on).__name__)
        s.last = ""; r, s.free, s.said_before = s.r, [], []; waits = ""                              # what is not settled yet is read once more together with what comes behind it
        for early, text in s.tells():
            so = lambda new: (waits + " " + new).strip()
            clock.sleep(.2); s.his_turn("pause"); s.watch()
            if r.random() < .1 and s.said_before:          # he takes the last sentence back
                d.command("Scratch that."); waits = d.raw; s.free += s.said_before; s.say("scratch that ->", d.wrong)
            for part in early:
                clock.sleep(.3); s.watch(); d.sofar = so(part); new = d.all(so(part))
                if len(new) > len(d.text): d.show(new)
                s.say("heard so far:", part, "->", d.wrong)
            d.raw = waits = so(text); d.text, d.sofar = d.all(waits), ""; d.show(d.text, True); waits = d.raw; s.say("heard:", text, "->", d.wrong)
            if s.r.random() < .5: d.settle(); waits = ""
        s.his_turn("pause"); s.watch(); d.finish(); s.say("done ->", sess.over)
        return s.wrong()

    def wrong(s):
        for b in s.boxes:
            if b.hurt: return f"letters of his were taken: {b.hurt}"
        for b in s.boxes:
            if b.stray: return f"typed into another box: {''.join(b.stray)!r}"
        boxes_ = [re.findall(r"[a-z]+", "".join(x if w == "ours" else " " for x, w in zip(b.text, b.who)).lower()) for b in s.boxes]
        there = sum(boxes_, []); copied = re.findall(r"[a-z]+", " ".join(s.sess.copied()).lower())
        for w in s.said:
            n = there.count(w)
            if n > 1 + s.did.count("goes") + bool(s.free and s.did) or max(b.count(w) for b in boxes_) > 1 + (s.did.count("goes") > 1) + bool(s.free and s.did): return f"{w!r} stands there {n} times"
            if not n and w not in copied and w not in s.split + s.free and not (s.did and s.wrong_first.get(w) in there): return f"{w!r} is lost: neither in a box nor copied"
        extra = [w for w in there if w not in s.said and not ((s.did or any(b.most is not None for b in s.boxes)) and any(x.startswith(w) or any(w in y for y in s.wrong_first.values()) or w in x and (s.split or "types" in s.did) for x in s.said))]          # half a word can stay where he went away in the middle of it
        if extra: return f"pieces of words are left: {extra}"
        return None


REAL = [(dictate, "pressed", getattr(dictate, "pressed", None)), (dictate, "time", dictate.time), (undo, "time", undo.time), (dictate, "threading", dictate.threading), (lastsaid, "threading", lastsaid.threading)]


def native_(box, window_id):
    """As Box.native, for the box of a story."""
    b = Story.now.on; box.hwnd, box.rich, box.at_once, box.many, box.el = b.hwnd, False, True, False, None; return False


def before(box, n):
    if box.page: return REAL_BOX["before"](box, n)
    b = next(x for x in Story.now.boxes if x.hwnd == box.hwnd); return "" if b.a != b.b else b.text[max(0, b.a - n):b.a]


REAL_BOX = {k: dictate.Box.__dict__[k] for k in ("native", "before", "untouched")}; U = dictate.native.u


class made_up:
    def __enter__(s):
        dictate.pressed = lambda was: (was is not None and was != Story.hand, Story.hand); dictate.time = undo.time = clock; dictate.threading = lastsaid.threading = Threads; dictate.Box.untouched = lambda b: False; dictate.Box.native, dictate.Box.before = native_, before; s.was = [(dictate, "focused", dictate.focused), (U, "SendMessageTimeoutW", U.SendMessageTimeoutW), (U, "GetWindowLongW", U.GetWindowLongW)]
        dictate.focused = lambda window_id: Story.now.on.hwnd if Story.now.on.at["window_id"] == window_id else 0; U.GetWindowLongW = lambda *a: 0
        U.SendMessageTimeoutW = lambda hwnd, kind, x, y, how, wait, out: next(b for b in Story.now.boxes if b.hwnd == hwnd).message(kind, x, y, out)
    def __exit__(s, *_): [setattr(m, k, v) for m, k, v in REAL + s.was]; [setattr(dictate.Box, k, v) for k, v in REAL_BOX.items()]


def one(seed, tell=False):
    clock.now = 1000.0; dictate.Box.latest = dictate.Box.open_end = (); dictate.Box.vague = None
    s = Story.now = Story(seed, tell); return s, s.run()


if __name__ == "__main__":
    kind, *more = sys.argv[1:] or ["same"]
    with made_up():
        if kind == "tell": s, w = one(int(more[0]), True); print(w or "all is well"); sys.exit(bool(w))
        end, first = (time.perf_counter() + float(more[0]), int(more[1])) if kind == "look" else (1e18, 0)
        n, bad = 0, {}
        while time.perf_counter() < end and (kind == "look" or n < 2000):
            s, w = one(first + n); n += 1
            if w: bad.setdefault(re.sub(r"'.*?'|\[.*\]", "_", w), []).append((len(s.did), first + n - 1, w))
    for k, v in bad.items(): print(len(v), k, sorted(v)[:4])
    print(f"{n} stories, {sum(map(len, bad.values()))} wrong"); sys.exit(bool(bad))
