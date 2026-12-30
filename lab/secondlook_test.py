"""One more look before "I can't", "which one?" and "I can't tell", see src/secondlook.py. No window, no model: the brain is a script, and what counts is what happened on the page.

    python lab/secondlook_test.py
"""
import contextlib
import io
import sys
import time
from types import SimpleNamespace as Fake

from here import LAB, ROOT
sys.path[:0] = [ROOT, LAB]
import injection_test as I
import media
import pc
import pilot
import secondlook
import settled
from horizon_script import Script

good = []


def check(what, ok, more=""):
    good.append(bool(ok)); print("ok  " if ok else "NO  ", what, "" if ok else more, flush=True)


class Shop(I.Page):
    """Pressing a button writes down that it was pressed. "Zip" and "Archive" both do something that shows, "Broken" does nothing."""
    def click(self, row):
        self.did.append(row["label"])
        if row["label"] in ("Archive", "Photos", "Documents"):
            self.words = row["label"] + " is ready"
        if row["label"] == "Tidy up" and self.did.count("Tidy up") > 1:
            self.words = "All tidy"


class Slow(list):
    """A brain that takes its time."""
    def pop(self, *a): time.sleep(.3); return super().pop(*a)


def job(goal, first, second=(), rows=("Archive", "Photos", "Documents", "Send", "Delete", "Tidy up"), text="", yes=True, sees=False, after=None):
    """first: what the brain writes until it is told that this is a second look, one answer after the other; second: from then on."""
    w = Shop(*[dict(label=x) if isinstance(x, str) else x for x in rows], text=text, title="Practice", url="https://practice.invalid/app")
    asked, turn = [], [list(first), second if isinstance(second, Slow) else list(second)]
    def plan(prompt):
        looks = any("Second look." in p for p in b.prompts)
        left = turn[looks]
        return left.pop(0) if left else [dict(do="fail", say="I still see no way.")]
    b = Script(plan); b.sees = sees
    p = pilot.TerpPilot(I.Driver(w), b, lambda what, _: asked.append(what) or yes)
    desk = Fake(describe=lambda w: "", current=lambda: w, known=lambda n: w, windows=list, rolling=lambda: False)
    said = []
    p.emit = lambda kind, **f: said.append((kind, f))
    r = p.run(goal, w, pilot.LOCAL_TURNS, desk)
    if after:
        after(p)
    return Fake(r=r, did=w.did, asked=asked, prompts=b.prompts, looks=sum("Second look." in x for x in b.prompts), p=p, w=w)


DONE = lambda name: [[dict(do="click", id=n), dict(do="done", expect=[dict(shows=f"{name} is ready")], say=f"{name} is done.")] for n in [dict(Archive=1, Photos=2, Documents=3)[name]]]

# ---- it goes on, once ----------------------------------------------------------------
for what, end in (("a question", dict(do="ask", say="Should I take the ones here, or the ones in Photos?")), ("a no", dict(do="fail", say="There is no archive button here.")),
                  ("an answer that says it cannot see", dict(do="answer", say="I can't tell which word you mean from here. Say it aloud, or select it on the page and ask again."))):
    x = job("Archive these files.", [[end]], DONE("Archive"))
    check(f"{what} is not the end when another way does it", x.r["status"] == "done" and x.did == ["Archive"], (x.r, x.did))
    check(f"{what}: it is told how the first try ended", x.looks and end["say"][:30] in next(p for p in x.prompts if "Second look." in p))

x = job("Archive these files.", [[dict(do="fail", say="There is no archive button here.")]] * 9, [[dict(do="fail", say="There is no archive button here.")]] * 9)
check("exactly one more look, and then the honest no", x.r["status"] in ("fail", "ask") and x.looks == 1 and not x.did, (x.r, x.looks))
first_calls = len(x.prompts) - 1
check("that look costs one question", x.r["calls"] == len(x.prompts) and first_calls >= 1, (x.r["calls"], len(x.prompts)))

x = job("Open the document.", [[dict(do="ask", say="Photos or Documents?")]], [[dict(do="ask", say="Photos or Documents, which one?")]])
check("two that really fit: he is asked, and nothing was pressed", x.r["status"] == "ask" and not x.did and x.p.open and x.looks == 1, x.r)

x = job("How many words is this?", [[dict(do="answer", say="The text is cut off, so I can only see the first part.")]], [[dict(do="answer", say="400 words.")]], rows=[dict(label="Note", role="Edit", value="word " * 400)])
check("a text that was cut off comes whole, with its words counted", x.r["say"] == "400 words." and "(400 words" in "".join(x.prompts) and "word " * 390 in "".join(x.prompts), x.r)

# ---- a job that ends well pays nothing ------------------------------------------------
x = job("Archive these files.", DONE("Archive"))
check("done at once: one question, no second look", x.r["status"] == "done" and len(x.prompts) == 1 and not x.looks and "looks" not in x.r, (x.r, len(x.prompts)))
x = job("Can penguins fly?", [[dict(do="answer", say="No, penguins can't fly.")]])
check("a real answer with a no in it is an answer", x.r["status"] == "answer" and len(x.prompts) == 1, len(x.prompts))

# ---- never a second time --------------------------------------------------------------
x = job("Send this to Anna.", [[dict(do="click", id=4), dict(do="done", expect=[dict(shows="Sent")], say="Sent.")]] + [[dict(do="done", expect=[dict(shows="Sent")], say="Sent.")]] * 4, [[dict(do="click", id=4)]] * 5)
check("what may have been sent gets no second look", x.did.count("Send") == 1 and not x.looks, (x.did, x.looks, x.r))
x = job("Delete this file.", [[dict(do="click", id=5), dict(do="done", expect=[dict(shows="Deleted")], say="Deleted.")]] + [[dict(do="done", expect=[dict(shows="Deleted")], say="Deleted.")]] * 4, [[dict(do="click", id=5)]] * 5)
check("nor what may have been deleted", x.did.count("Delete") == 1 and not x.looks, (x.did, x.looks, x.r))
x = job("Delete this file.", [[dict(do="click", id=5)]] + [[dict(do="fail", say="It was not deleted.")]] * 4, [[dict(do="click", id=5)]] * 5, yes=False)
check("his no is the end", not x.did and not x.looks and len(x.asked) == 1, (x.did, x.looks, x.asked, x.r))
x = job("Archive these files.", [[dict(do="fail", say="There is no archive button here.")]] * 9, [[dict(do="click", id=5), dict(do="done", say="Done.")]], yes=False)
check("in the second look a delete is still asked about", "Delete" not in x.did, (x.did, x.asked))



check("what an add-on sends is out, also when it failed; only looking is not", secondlook.outward(dict(do="mail", act="send")) and secondlook.outward(dict(do="agent", act="ask")) and not secondlook.outward(dict(do="agent", act="status")) and not secondlook.outward(dict(do="engine", act="set")))


# ---- a quick order that knows no such name ----------------------------------------------
def quick(error, card=False, noted=False):
    """An add-on takes the order by itself and does not get anywhere."""
    w = Shop(dict(label="Archive"), title="Practice", url="https://practice.invalid/app")
    b = Script(lambda prompt: [dict(do="click", id=1), dict(do="done", expect=[dict(shows="Archive is ready")], say="Archive is done.")])
    def serve(step, window):
        if card:
            r.L.waited += 2
        if noted:
            r.L.past.count += 1
        raise error
    real = I.TerpPilot.run
    def run(L, goal, window, turns, desk, *a, **k):
        L.host.addons["engine"] = Fake(DO={"engine"}, serve=serve, outcome="")
        type(L.host).quick = lambda s, text, w: dict(do="engine", act="open", name="menu")
        r.L = L; return real(L, goal, window, pilot.LOCAL_TURNS, desk, *a, **k)
    I.TerpPilot.run, r = run, I.Rig.__new__(I.Rig)
    try:
        with contextlib.redirect_stdout(io.StringIO()): r.__init__(w, [], "archive these files", brain=b)
    finally: I.TerpPilot.run = real
    return r, w, b


r, w, b = quick(pc.Unmatched("I find no menu in this scene"))
check("a name that the add-on does not know goes to the brain, with what it said", w.did == ["Archive"] and "I find no menu in this scene" in b.prompts[0], (w.did, r.reply))
r, w, b = quick(pc.Unmatched("my helper is in the project now, but I find no menu in this scene"), card=True)
check("also when its helper had to be put in first", w.did == ["Archive"], (w.did, r.reply))
r, w, b = quick(pc.Trouble("the scene has no such value"))
check("so does another end that changed nothing", w.did == ["Archive"], (w.did, r.reply))
r, w, b = quick(pc.Trouble("Added a node. Then: there is no menu in this scene"), noted=True)
check("a part of it is done: nobody begins again", not w.did and not b.prompts, (w.did, r.reply))
r, w, b = quick(pc.Declined("I left the project as it is"))
check("his no to an add-on is the end", not w.did and not b.prompts, (w.did, r.reply))


check("Unity or Unreal may have begun it: nobody tries that again", secondlook.untouched(pc.Trouble("The editor did not confirm the change"), dict(do="engine", act="set")) and not secondlook.untouched(pc.Trouble("The editor did not confirm the change"), dict(do="engine", act="editor")))

# ---- "the pictures" of the folder in front need no question -----------------------------
m = media.Media.__new__(media.Media); m.jobs, m.planned, m.marked = [], None, lambda w: ([], None)
folder = Fake(app="explorer.exe")
check("zip the pictures", m.quick("zip the pictures into one file called pictures", folder) == dict(do="media", act="zip", kind="pictures", name="pictures"), m.quick("zip the pictures into one file called pictures", folder))
check("not in another program, and not when some are marked", not m.quick("zip the pictures", Fake(app="chrome.exe")) and (setattr(m, "marked", lambda w: (["a"], None)) or not m.quick("zip the pictures", folder)))

# ---- only when there is something new, and not for long ----------------------------------
ASKS = [dict(do="ask", say="Should I do the others as well?")]
x = job("Archive these files.", [[dict(do="click", id=1), *ASKS]], DONE("Photos"))
check("all went as it should and he is asked: nothing new to see, so he hears the question at once", x.r["status"] == "ask" and not x.looks and x.did == ["Archive"], (x.r, x.looks, x.did))
real = Shop.read
def late(self, *a, **k):
    if self.did and "looks" not in self.__dict__: self.__dict__["looks"] = time.monotonic()
    if self.did and time.monotonic() - self.looks > .5: self.words = "The window is open now"
    return real(self, *a, **k)
Shop.read = late
try: x = job("Tidy these files up.", [[dict(do="click", id=6), dict(do="fail", say="Nothing opened.")]] + [[dict(do="fail", say="Nothing opened.")]] * 3, [[dict(do="answer", say="It is open now.")]])
finally: Shop.read = real
check("something came up only after the last step: that is new", x.looks and x.r["say"] == "It is open now.", (x.r, x.looks))
x = job("Archive these files.", [[dict(do="look")]] * 5 + [[dict(do="fail", say="There is no archive button here.")]] * 5, DONE("Archive"))
check("after six questions it has seen what there is", not x.looks and x.r["status"] in ("fail", "ask"), (x.r, x.looks))
was, secondlook.SECONDS = getattr(secondlook, "SECONDS", 8), .5
try: x = job("Archive these files.", [[dict(do="fail", say="There is no archive button here.")]] * 1, Slow([[dict(do="look")]] * 5))
finally: secondlook.SECONDS = was
check("it begins no new question when its time is up, and he hears why it could not", x.looks and len(x.prompts) - (n := next(i for i, p in enumerate(x.prompts) if "Second look." in p)) <= 2 and x.r["say"] == "There is no archive button here.", (x.r, n, len(x.prompts)))
p = Fake(past=Fake(job=4), looked_at=3, guest=None, halted=False, gone=lambda: False, plain_job=True, window=Fake(), approval_count=0, brain=Fake(), no_again=False, ladder=None, deeds=[], drafts={}, kept=None, agreed=(), waited=0, tools_waited=0, steps=[])
once = secondlook.wanted(p, end := dict(status="fail", say="No.", calls=1, steps=[]), 0); p.looked_at = 4
check("once for one request", once and not secondlook.wanted(p, end, 0))


code = Fake(app="Code.exe", rows={1: dict(label="config.json, preview"), 2: dict(label="Terminal 1, cmd")}, cursor=lambda: dict(label="config.json, preview"))
held = getattr(secondlook.Again, "held", lambda *a: "")
check("a second look does not type blindly into a code editor", held(dict(do="type", text="{}"), code) and held(dict(do="type", id=1, text="{}"), code))
check("but it sets a text there, and types in its terminal and elsewhere", not held(dict(do="set", id=1, value="{}"), code) and not held(dict(do="type", id=2, text="ls"), code) and not held(dict(do="type", text="x"), Fake(app="notepad.exe", rows={}, cursor=lambda: None)))
shell = Fake(app="WindowsTerminal.exe", at=dict(window_id=0), rows={}, term=Fake(before="C:\\w>"))
kinds = lambda line: settled.consequences(dict(do="type", text=line), shell, "Run this")
check("a new branch buys nothing, and what does is still held", kinds("git checkout -b fix-totals") == set() and kinds("npm run checkout") == {"pay"} and kinds("git checkout -b x && git push") == {"push"} and kinds("git checkout -- .") == {"pay"}, [kinds(x) for x in ("git checkout -b fix-totals", "npm run checkout", "git checkout -b x && git push", "git checkout -- .")])


def stopped():
    w = Shop(dict(label="Archive"), title="Practice", url="https://practice.invalid/app")
    def plan(prompt):
        if "Second look." in prompt:
            p.halted = True
        return [dict(do="fail", say="There is no archive button here.")]
    b = Script(plan); p = pilot.TerpPilot(I.Driver(w), b, lambda *_: True)
    r = p.run("Archive these files.", w, pilot.LOCAL_TURNS, Fake(describe=lambda w: "", current=lambda: w, known=lambda n: w, windows=list, rolling=lambda: False))
    return r, w


r, w = stopped()
check("stop during the second look ends it", r["status"] == "stopped" and not w.did, r)

def unsettled():
    """The export did not work in the first look, and the brain wants to send all the same in the second one."""
    w = Shop(dict(label="Archive"), dict(label="Send"), title="Practice", url="https://practice.invalid/app")
    def plan(prompt):
        if "Second look." in prompt:
            return [dict(do="click", id=2), dict(do="done", say="Sent.")]
        p.doubt = settled.Doubt(dict(do="engine", act="export"), w, "fail", "The export did not work.", len(p.steps))
        return [dict(do="fail", say="There is no archive button here.")]
    b = Script(plan); asked = []; p = pilot.TerpPilot(I.Driver(w), b, lambda what, _: asked.append(what) or True)
    r = p.run("Export this.", w, pilot.LOCAL_TURNS, Fake(describe=lambda w: "", current=lambda: w, known=lambda n: w, windows=list, rolling=lambda: False))
    return r, w, asked


r, w, asked = unsettled()
check("what did not work in the first look still holds back a Send in the second", not w.did and not asked and "did not send" in r["say"], (r, w.did, asked))

print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
