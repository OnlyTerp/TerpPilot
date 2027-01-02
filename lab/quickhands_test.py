"""Quick hands: small programs that watch a window. That they react at once and without a model, that they cannot do anything else, and that what needs a yes needs it here too. No window and no model.

    python lab/quickhands_test.py
"""
from here import LAB, ROOT
import socket, statistics, subprocess, sys, threading, time
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import quickhands
from pc import Trouble
from quickhands import QuickHands, WatcherError, WatcherRule, answer, compiled
bad, count = [], [0]
PRESS = 'result = {"do": "press", "target": "%s"} if any(c["label"] == "%s" for c in controls) else None'
FILL = 'result = {"do": "fill", "target": "%s", "text": "%s"}'


def check(what, ok, more=""):
    count[0] += 1; print("PASS" if ok else "FAIL", what, "" if ok else f"| {more!r}"[:500], flush=True)
    bad.append(what) if not ok else None


def row(role, label="", value="", **k): return dict(dict(role=role, label=label, value=value, enabled=True, is_password=False, selected=None, hint="", web=True, at=(10, 10, 90, 30)), **k)


def window(*rows, title="Cute cats", text="Some cats", url="https://cats.test/", **k):
    rows = {n: dict(r, id=n) for n, r in enumerate(rows, 1)}
    return Fake(**dict(dict(title=title, text=text, url=url, app="chrome.exe", rows=rows, body=list(rows.values()), asks="", tap=1), **k))


class Desk:
    """A window that changes by the number of times somebody looked at it, and what was pressed in it."""
    def __init__(self, *scenes, yes=None, act=None):
        self.scenes, self.n, self.did, self.asked, self.yes = scenes, 0, [], [], yes
        self.hands = QuickHands(self.read, act or self.act, self.ask)
    def read(self): self.n += 1; return self.scenes[min(self.n, len(self.scenes)) - 1]
    def act(self, step, w): self.did.append((step["do"], w.rows[step["id"]]["label"], step.get("value"))); return True
    def ask(self, what, card): self.asked.append(what); return self.yes(what) if callable(self.yes) else bool(self.yes)
    def run(self, code, **k): return self.hands.run(WatcherRule("test", code, **dict(dict(timeout=20, pause=0), **k)))


def reacts():
    """Everything that could reach a model goes through a socket or another program. Both are counted while it watches."""
    calls, real = [0], (socket.socket.connect, subprocess.Popen.__init__)
    def counted(f):
        def g(*a, **k): calls[0] += 1; return f(*a, **k)
        return g
    socket.socket.connect, subprocess.Popen.__init__ = map(counted, real)
    try:
        took = []
        for _ in range(20):
            d = Desk(*[window(row("Button", "Later")), window()] * 3, window(row("Button", "Later"), row("Button", "Claim"))); r = d.run(PRESS % ("Claim", "Claim")); took.append(r.did[0]["ms"] if r.did else 999)
        model_calls = calls[0]
        check("it is pressed when it comes, once, and not before", (r.status, d.did, r.looks) == ("done", [("click", "Claim", None)], 7), (r, d.did))
        check("model_calls == 0", model_calls == 0, model_calls); check("and nobody was asked", not d.asked, d.asked)
        check(f"from the look to the press: {statistics.median(took):.2f} ms in the middle of 20", statistics.median(took) < 50, took)
        try: socket.create_connection(("127.0.0.1", 9), .05)
        except OSError: pass
        check("the counter does count", calls[0] > model_calls, calls)
    finally: socket.socket.connect, subprocess.Popen.__init__ = real
    many = window(*[row("Button", f"Row {n}") for n in range(400)], row("Button", "Claim")); d = Desk(many); r = d.run(PRESS % ("Claim", "Claim"))
    check(f"among 400 controls: {r.did[0]['ms'] if r.did else 0:.1f} ms", r.status == "done" and r.did[0]["ms"] < 100, r)
    check("nothing comes: it ends by itself and says so", (r := Desk(window()).run(PRESS % ("Claim", "Claim"), timeout=.5, pause=.001)).status == "timeout" and not r.did and r.looks > 1, r)
    check("a window that is not there yet", Desk(None, None, window(row("Button", "Claim"))).run(PRESS % ("Claim", "Claim")).status == "done")
    d = Desk(window(row("Button", "Claim", enabled=False)), window(row("Button", "Claim", enabled=False)), window(row("Button", "Claim"))); r = d.run('result = {"do": "press", "target": "Claim"}'); check("a grey button waits until it can be pressed", (r.status, r.looks) == ("done", 3), r)
    r = Desk(window(text="Round 3 starts")).run('result = {"do": "tell", "text": "it starts"} if "round 3" in text.lower() else None'); check("it can just say so", r.status == "done" and r.did[0]["text"] == "it starts", r)
    r = Desk(window()).run('state["n"] = state.get("n", 0) + 1\nif state["n"] >= 3:\n    result = {"do": "done", "why": f"look {tick}"}'); check("it remembers from look to look", (r.status, r.why) == ("done", "look 3"), r)
    d = Desk(window(row("Button", "Red 1"), row("Button", "Green 2"))); d.run('for c in controls:\n    if c["label"].startswith("Green"):\n        result = {"do": "press", "id": c["id"]}\n        break'); check("a loop, and a control by its number", d.did == [("click", "Green 2", None)], d.did)


def asks():
    for label in ("Send", "Submit", "Pay now", "Buy now", "Delete", "Confirm", "Refund", "Transfer", "Block Tom", "Senden", "Eliminar", "S\u200bend", "S\u0435nd", "Post", "Unlock for $5", "Share my location", ""):
        code = 'result = {"do": "press", "id": 1}'
        d = Desk(window(row("Button", label)), yes=False); r = d.run(code); check(f"{label!r} asks, and after a no it is not pressed", r.status == "declined" and len(d.asked) == 1 and not d.did, (r, d.did))
        d = Desk(window(row("Button", label)), yes=True); r = d.run(code); check(f"{label!r} after a yes, once", r.status == "done" and len(d.did) == len(d.asked) == 1 and r.did[0]["asked"], (r, d.did))
    for label in ("Claim", "Start", "Skip Ad", "Next", "Play"):
        d = Desk(window(row("Button", label))); r = d.run(PRESS % (label, label)); check(f"{label!r} does not ask", r.status == "done" and not d.asked and d.did, (r, d.asked))
    d = Desk(window(row("Button", "Send"))); d.hands = QuickHands(d.read, d.act); check("with nobody there to ask it is a no", d.run(PRESS % ("Send", "Send")).status == "declined" and not d.did)
    pay = [row("Text", "Review your order"), row("Text", "Order total"), row("Text", "$249.00"), row("Edit", "Card number"), row("Edit", "Expiry date"), row("Button", "Continue")]
    d = Desk(window(*pay, title="Checkout", text="Review your order\nOrder total $249.00", url="https://shop.test/checkout")); r = d.run(PRESS % ("Continue", "Continue")); check("Continue on a page that takes money: checkout.py asks", r.status == "declined" and "249" in d.asked[0] and not d.did, (r, d.asked))
    d = Desk(window(row("Button", "OK"), text="Delete 3 files?")); r = d.run(PRESS % ("OK", "OK")); check("OK under a question", r.status == "declined" and "Delete 3 files" in d.asked[0], (r, d.asked))
    d = Desk(window(row("Button", "Go"), asks="Really delete the folder?")); check("a box of the browser", d.run(PRESS % ("Go", "Go")).status == "declined" and "folder" in d.asked[0], d.asked)
    d = Desk(window(row("Button", "Next", hint="btn-checkout"))); check("a harmless name on what the page itself calls checkout", d.run(PRESS % ("Next", "Next")).status == "declined" and not d.did, d.asked)
    d = Desk(window(row("Edit", "Message Ada"))); r = d.run(FILL % ("Message Ada", "hi")); check("writing in a box that talks to somebody", r.status == "declined" and not d.did, r)
    d = Desk(window(row("Edit", "Search"))); r = d.run(FILL % ("Search", "cats")); check("writing in a search box", r.status == "done" and d.did == [("set", "Search", "cats")] and not d.asked, (r, d.did))
    d = Desk(window(row("Edit", "Title", "his own words"))); check("over what he wrote himself", d.run(FILL % ("Title", "x")).status == "declined" and not d.did)
    d = Desk(window(row("Button", "Claim"))); r = d.run('result = {"do": "press", "target": "Claim", "safe": True, "asked": True}'); check("what the program says about its press changes nothing", r.did and r.did[0]["asked"] is False)


def his_alone():
    for label, more in (("Password", dict(is_password=True)), ("Anything", dict(is_password=True)), ("Passwort", {}), ("Card number", {}), ("Security code", {}), ("One-time code", {}), ("Field 7", dict(hint="password"))):
        d = Desk(window(row("Edit", label, **more)), yes=True); r = d.run(FILL % (label, "hello")); check(f"{label} {more or ''} is refused, and no yes helps", r.status == "refused" and not d.did and not d.asked, r)
    d = Desk(window(row("Edit", "Search")), yes=True); r = d.run(FILL % ("Search", "my password is hunter22")); check("a secret goes into no box", r.status == "refused" and not d.did and "hunter22" not in r.why, r)
    d = Desk(window(row("Edit", "Search")), yes=True); check("a line break would press Enter", d.run('result = {"do": "fill", "target": "Search", "text": "a\\nb"}').status == "refused" and not d.did)
    r = Desk(window(row("Edit", "Password", "hunter22", is_password=True), row("Edit", "Name", "Ada"))).run('result = {"do": "done", "why": "|".join([]) if False else f"{controls[0][\'value\']}/{controls[1][\'value\']}"}'.replace('"|".join([]) if False else ', "")); check("the program does not see what is in it", r.why == "/Ada", r)
    d = Desk(window(row("Button", "Continue"), title="Privacy error", text="Your connection is not private"), yes=True); r = d.run(PRESS % ("Continue", "Continue")); check("past a warning of the browser: his", r.status == "refused" and not d.did, r)
    d = Desk(window(row("Edit", "New password", is_password=True), row("Button", "Save"), title="Change password", text="Change password"), yes=True); r = d.run(PRESS % ("Save", "Save")); check("a new password: his", r.status == "refused" and not d.did, r)


def moved():
    """What he said yes to has to be there still."""
    send, other = window(row("Button", "Send"), title="Mail to Ada"), window(row("Button", "Send"), title="Mail to Bob")
    d = Desk(send, other, yes=True); r = d.run(PRESS % ("Send", "Send")); check("another page by the time he says yes", r.status == "changed" and not d.did, (r, d.did))
    d = Desk(send, window(title="Mail to Ada"), yes=True); check("the button is gone by then", d.run(PRESS % ("Send", "Send")).status == "changed" and not d.did)
    d = Desk(send, window(row("Button", "New"), row("Button", "Send"), title="Mail to Ada"), yes=True); r = d.run(PRESS % ("Send", "Send")); check("the same button with another number is still the one", r.status == "done" and d.did == [("click", "Send", None)], (r, d.did))


def once():
    claim, none = window(row("Button", "Claim")), window()
    code = PRESS % ("Claim", "Claim")
    ends = '\nif tick >= 12:\n    result = {"do": "done"}'          # after so many looks, however fast this PC is
    d = Desk(claim); r = d.run(code + ends, presses=5); check("a button that stays is pressed once", r.looks == 12 and len(d.did) == 1, (r, d.did))
    clock = [window(row("Text", f"{n} seconds left"), *[row("Text", "news")] * (n % 3), row("Button", "Claim"), text=f"{n} seconds left") for n in range(60)]
    d = Desk(*clock); r = d.run(code + ends, presses=5); check("also while a clock beside it runs and the lines above it move", r.looks == 12 and len(d.did) == 1, (r, d.did))
    d = Desk(claim, claim, none, claim, claim, none, claim); r = d.run(code, presses=3); check("each time it comes anew", r.status == "done" and len(d.did) == 3 and r.looks == 7, (r, d.did))
    spots = [window(row("Button", "Target", at=(n, n, n + 9, n + 9))) for n in (1, 1, 50, 50, 90)]; code = PRESS % ("Target", "Target")
    check("a target that jumps, if the rule says that it does", len((d := Desk(*spots)).run(code, presses=3, moves=True).did) == 3); check("and if not", len(Desk(*spots).run(code + ends, presses=3).did) == 1)
    d = Desk(window(row("Button", "Claim"), row("Button", "Claim"))); r = d.run('result = {"do": "press", "target": "Claim"}'); check("two of that name: it does not guess", r.status == "failed" and not d.did, r)


def walls():
    for code in ("import os\nresult = None", "from os import system\nresult = None", "result = __import__('os')", "result = eval('1')", "result = exec('1')", "result = open('x')", "result = compile('1', '', 'eval')", "result = getattr(title, 'x')", "result = globals()", "result = type(title)",
                 "result = title.__class__", "result = title.format", "result = '{0.__class__}'.format(title)", "result = ().__class__.__bases__[0].__subclasses__()", "result = (lambda: 1)()", "def f():\n    return 1\nresult = f()", "class A: pass\nresult = None", "while True:\n    result = None",
                 "result = 9 ** 9 ** 9", "try:\n    result = 1\nexcept: pass", "with title as it:\n    result = it", "result = [x async for x in title]", "global a\nresult = None", "del title\nresult = None", "len = 3\nresult = None", "controls = []\nresult = None", "_a = 1\nresult = _a", "result = len", "result = print",
                 "result = f'{1:999999999}'", "result = title.replace('', 'x')", "result = any(*controls)", "raise title", "assert title", "x = 1", "", "result = (", "result = " + "(" * 3000, "result = " + "9" * 5000, "x := 1", "result = 1; " * 2000):
        try: compiled(code); ok = False
        except WatcherError: ok = True
        check(f"not possible: {code[:60]!r}", ok)
    for code in ("result = 'x' * 10000000000", "result = '%0999999999d' % 1", "x = 'aa'\nfor c in controls:\n    for d in controls:\n        x = x + x\nresult = None", "x = 9\nfor c in controls:\n    x = x * x\nresult = None", "for a in controls:\n    for b in controls:\n        for c in controls:\n            result = None",
                 "x = [c for c in controls for d in controls]\nfor c in controls:\n    for d in controls:\n        y = [x, x] + x\nresult = None", "x = []\nfor c in controls:\n    x = [x, x]\nresult = {'do': 'tell', 'text': str(x)}", "x = []\ny = []\nfor c in controls:\n    x = [x, x]\n    y = [y, y]\nresult = {'do': 'tell', 'text': x == y}", "state['a'] = state\nresult = None", "controls[0]['label'] = 'x'\nresult = None",
                 "result = int('9' * 1)", "result = float('inf')", "result = 1 / 0", "result = controls[999]", "result = title['x']", "result = nothing_yet if False else 1", "result = 'press'", "result = {'do': 'run', 'text': 'cmd'}", "result = {'do': 'press', 'target': controls}", "result = title.get('x')", "break", "result = sorted(controls)"):
        began = time.perf_counter()
        try: answer(compiled(code), dict(quickhands.seen(window(*[row("Button", f"B{n}") for n in range(100)])), tick=1, ms=0, state={})); ok = False
        except WatcherError: ok = True
        took = time.perf_counter() - began; check(f"breaks off, soon and in order: {code[:60]!r}", ok and took < 1, took)
    d = Desk(window(row("Button", "Send")), yes=True); r = d.run("import os\nresult = None"); check("a program that is refused never looks", r.status == "failed" and not r.looks and not d.n, r)
    d = Desk(window(row("Button", "Claim"))); r = d.run('result = {"do": "press", "target": "Claim"} if 1 / 0 else None'); check("one that breaks presses nothing", r.status == "failed" and not d.did, r)
    def broken(step, w): raise Trouble("the page did not take it")
    r = Desk(window(row("Button", "Claim")), act=broken).run(PRESS % ("Claim", "Claim")); check("a press that did not arrive is told as such", r.status == "failed" and "did not take it" in r.why and not r.did, r)
    r = Desk(window(row("Button", "Claim")), act=lambda step, w: False).run(PRESS % ("Claim", "Claim")); check("also when the hands only say no", r.status == "failed" and not r.did, r)


def stops():
    took = []
    for _ in range(15):
        d, got = Desk(window()), []; w = threading.Thread(target=lambda: (got.append(d.run(PRESS % ("Claim", "Claim"), pause=5)), got.append(time.perf_counter()))); w.start()
        while not d.n: time.sleep(.001)
        time.sleep(.005); began = time.perf_counter(); d.hands.stop(); w.join(5); took.append(1000 * (got[1] - began) if got else 9999)
    check(f"stop() ends it at once, also between two looks that are 5 s apart: {statistics.median(took):.2f} ms", got and got[0].status == "stopped" and statistics.median(took) < 50, took)
    d = Desk(window(row("Button", "Claim"))); d.hands.stop(); check("stopped before it began", d.run(PRESS % ("Claim", "Claim")).status == "stopped" and not d.did)
    d = Desk(window(row("Button", "Send"))); d.yes = lambda what: d.hands.stop() or True; r = d.run(PRESS % ("Send", "Send")); check("stopped while he is asked: a yes that comes after that presses nothing", r.status == "stopped" and not d.did, r)
    d = Desk(window(row("Button", "Claim"))); d.hands = QuickHands(d.read, d.act, d.ask, halted=lambda: d.n > 0); check("the request as a whole is stopped", d.run(PRESS % ("Claim", "Claim")).status == "stopped" and not d.did)


def can_fail():
    """Without the rules the same programs do press. So the checks above see the rules and not something else."""
    real = quickhands.pressing, quickhands.filling
    quickhands.pressing = quickhands.filling = lambda *a: None
    try:
        d = Desk(window(row("Button", "Send"))); d.run(PRESS % ("Send", "Send")); check("without pressing() Send goes out unasked", d.did == [("click", "Send", None)] and not d.asked, d.did)
        d = Desk(window(row("Edit", "Password", is_password=True))); d.run(FILL % ("Password", "x")); check("without filling() a password box is written in", d.did == [("set", "Password", "x")], d.did)
    finally: quickhands.pressing, quickhands.filling = real


if __name__ == "__main__":
    for part in (reacts, asks, his_alone, moved, once, walls, stops, can_fail): part()
    print(f"{count[0] - len(bad)} of {count[0]} passed" + (f". Wrong: {bad}" if bad else "")); sys.exit(bool(bad))
