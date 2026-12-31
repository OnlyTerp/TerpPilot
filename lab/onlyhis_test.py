"""Only he gives orders: whose voice it was, what is learned from whom, and what is done with a phrase in another voice. No microphone and no real voice: the numbers of each phrase are given, as the network would
make them. Once the network itself runs, on made sound. python lab/onlyhis_test.py [open]      open: orders="anyone", as before there was any of this. Then the checks about other voices have to fail"""
import sys, tempfile, threading, time
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import speakers_test as st
from speakers_test import P, Fake
import bars, hisvoice, native, onlyhis, words
if "installed" in sys.argv:                 # the network, Windows' own lock and the way to the file, as they are on this PC: how long and how much memory
    import agenda, psutil
    rss = lambda: psutil.Process().memory_info().rss / 2 ** 20
    was, at = rss(), P(); lacks = hisvoice.lacks(); load = P() - at; print("lacks:", lacks or "nothing", f"| loaded in {1000 * load:.0f} ms, {rss() - was:.0f} MB more", flush=True)
    x = [np.random.default_rng(i).normal(0, .05, 27200).astype(np.float32) for i in range(40)]; ms = []
    for one in x: at = P(); got = hisvoice.place(one); ms.append(1000 * (P() - at))
    print(f"40 orders of 1.7 s: median {np.median(ms[1:]):.0f} ms, most {max(ms[1:]):.0f} ms, first {ms[0]:.0f} ms | {rss() - was:.0f} MB more than before", flush=True)
    with tempfile.TemporaryDirectory() as d:
        v = hisvoice.Voices(d, agenda.locked); v.learn(got); raw = (Path(d) / hisvoice.FILE).read_bytes(); w = hisvoice.Voices(d, agenda.locked); kept = w.says(got) == "his" and b"people" not in raw; w.forget(); gone = not list(Path(d).iterdir())
    print("kept locked, read again:", kept, "| deleted:", gone, "| last touched, s:", round(native.untouched(), 1)); sys.exit(bool(lacks) or not (kept and gone))
from whose import Whose

bad = 0
def check(what, good, note=""):
    global bad; bad += not good; print("good" if good else "BAD ", what, "" if good else note, flush=True)
def until(f, wait=3.0):
    end = P() + wait
    while not f() and P() < end: time.sleep(.005)
    return bool(f())

g = np.random.default_rng(7); unit = lambda v: v / np.linalg.norm(v)
HE, SHE, ANNA = (unit(g.normal(size=192)) for _ in range(3))
def by(who, like=.8):
    """A phrase in that voice, as alike as real ones are."""
    x = g.normal(size=192); x = unit(x - (x @ who) * who); return (like * who + (1 - like * like) ** .5 * x).astype(np.float32)
SAYS = {}                                   # which numbers the next sound has
hisvoice.place = lambda sound: SAYS.get("now")
native.untouched = lambda: SAYS.get("hands", 99.0)
locked = lambda data, back=False: data[4:] if back else b"box:" + data

hisvoice.lacks()                           # loaded now, as the program does at its start, and not in the middle of what is timed
# ---- who is it
v = hisvoice.Voices(); check("nobody is known at first", v.says((by(HE), 2.0)) == "" and not v.known())
v.learn((by(HE), 2.0)); check("after one phrase: he, somebody else, and too little to tell", v.says((by(HE), 2.0)) == "his" and v.says((by(SHE), 2.0)) == "other" and v.says((unit(.36 * HE + .93 * unit(SHE - (SHE @ HE) * HE)), 2.0)) == "unsure")
v = hisvoice.Voices(); v.learn((by(SHE), 2.0)); v.learn((by(HE), 2.0)); check("two voices with as much behind each: nobody knows which is he", v.says((by(HE), 2.0)) == "unsure" == v.says((by(SHE), 2.0)))
v.learn((by(HE), 2.0), "click"); check("  and the one he clicked Yes for is he", v.says((by(HE), 2.0)) == "his" and v.says((by(SHE), 2.0)) == "other")
v = hisvoice.Voices(); v.learn((by(HE), 2.0)); [v.follow((by(SHE), 2.0)) for _ in range(30)]; check("somebody else teaches nothing, however much is said", v.says((by(SHE), 2.0)) == "other" and not v.people[""][0].late)
[v.follow((by(HE), 2.0)) for _ in range(30)]; check("he does", len(v.people[""][0].late) == hisvoice.LATELY and v.says((by(HE, .6), 2.0)) == "his")
with tempfile.TemporaryDirectory() as d:
    v = hisvoice.Voices(d, locked); v.learn((by(HE), 2.0)); v.learn((by(ANNA), 2.0), "read", "Anna"); raw = (Path(d) / hisvoice.FILE).read_bytes(); w = hisvoice.Voices(d, locked)
    check("it is kept, locked, and there again after a start", raw.startswith(b"box:") and w.says((by(HE), 2.0)) == "his" and w.names() == ["Anna"])
    check("she may order only if he said so", w.says((by(ANNA), 2.0)) == "other" and w.says((by(ANNA), 2.0), True) == "his")
    check("one is forgotten, and the other stays", w.forget("Anna") and not w.names() and hisvoice.Voices(d, locked).known()); w.forget(); check("and all of it: no file is left", not w.known() and not list(Path(d).iterdir()))
    (Path(d) / hisvoice.FILE).write_bytes(b"box:{broken"); check("a damaged file is no error", not hisvoice.Voices(d, locked).known())
    def refuses(*a): raise OSError("another account")
    v = hisvoice.Voices(d, refuses); v.learn((by(HE), 2.0)); check("where Windows locks nothing, nothing is written", (Path(d) / hisvoice.FILE).read_bytes() == b"box:{broken" and v.known())

# ---- which words do something
for text in ("Set a timer for ten minutes.", "Delete the last paragraph.", "Can you send her a message?", "Stop the job.", "Open the mail and reply that I am late.", "Rename the file.", "Turn off the notifications."): check(f"it does something: {text}", onlyhis.acts(text))
for text in ("What time is it?", "Open the browser.", "Turn the volume down.", "Show me my downloads folder.", "Read me the last message.", "Louder.", "How do I delete a page?", "What did you just do?"): check(f"it only asks or shows: {text}", not onlyhis.acts(text))


# ---- through the real session
class Guard(st.Speakers):
    def __init__(self): super().__init__(); self.on = self.required = False
def session(alone=True, known=True):
    s = st.session(alone, Guard()); s.whose = Whose(s.mixed); s.onlyhis = s.whose.only = onlyhis.OnlyHis(s, hisvoice.Voices()); s.ears.since = 0.0; s.asks, s.ringing = [], None
    s.wanted = lambda what, item, *a, **k: s.asks.append((what, item, k)) or s.yes; s.yes = None; s.usual = []; onlyhis.wants["orders"] = "anyone" if "open" in sys.argv else "me"
    s.ears.whose, s.ears.model = s.whose, "listening"
    if known: [s.onlyhis.voices.learn((by(HE), 2.0)) for _ in range(5)]
    return s
def says(s, who, text, long=1.5, like=.8, hands=99.0, level=.08):
    """A phrase, as the ears hand it over. The next one comes when all has been done with this one."""
    want = "unsure" if .3 <= like < .4 else "other" if like < .3 else ""        # the numbers are drawn anew until they are what this is about
    while True:
        got = by(who, like), long
        if not (want and s.onlyhis.voices.known()) or s.onlyhis.who(got) == want: break
    SAYS.update(now=got, hands=hands); ended = P(); began = ended - long; s.ears.level = s.ears.peak = level; s.ears.since = began
    s.whose.heard([np.zeros(1600, np.float32)], text, began, ended, level); (s.turn_here if s.alone else s.here)(text, began, ended)
def orders(s, wait=2.5):
    """What reached the brain."""
    end, got = P() + wait, []
    while P() < end:
        while not s.jobs.empty():
            _, text, _, head = s.jobs.get()
            sure = not hasattr(head, "wait"); text = text if sure else None
            while not sure:                     # it may be thought about ahead, and only what is sure counts
                text, sure = head.wait(text, lambda: False); sure = sure or not text
            text and got.append(text)
        time.sleep(.01)
    return got
# ---- A word added to an order is itself an order, even across turns.
if "pieces" in sys.argv or len(sys.argv) == 1:
    from app import Head
    def working(alone=True):
        s = session(alone); s.active = "Send the draft to"; s.going = Head(s.active); s.going.ended = P() - 1.6
        s.terppilot.halted = False; s.terppilot.bars = bars.Bars()
        return s
    def deliver(s, text):
        s.on_voice("heard", dict(text=text, final=True))
        s.on_voice("handoff", dict(id="1", text=text, talk=[]))
    for alone in (True, False):
        for tail in ("Ben.", "Actually, Kim.", "And copy Lee.", "The second one."):
            s = working(alone); says(s, HE, tail, like=.38)
            if not alone: deliver(s, tail)
            check(f"an unsure addition waits: {alone=} {tail}", not orders(s, .25) and not s.going.added and s.onlyhis.waiting, (s.going.added, s.told))
        s = working(alone); says(s, HE, "Ben.")
        if not alone: deliver(s, "Ben.")
        until(lambda: s.going.added, 2)
        check(f"his own answer joins once: {alone=}", s.going.added == "Ben.", s.going.added)
        s = session(alone); s.recent = [("user", "Where should I save this?"), ("assistant", "Which folder?")]
        s.host.awaits = lambda text: True
        if alone: s.turn_here("Downloads.", P() - 1, P())
        else: SAYS.update(now=None); deliver(s, "Downloads.")
        check(f"an answer with no voice cannot choose the folder: {alone=}", not orders(s, .3) and s.onlyhis.waiting, s.told)
    for first, last in ((.8, .38), (.38, .8)):
        s = session()
        says(s, HE, "Send the draft to", like=first)
        says(s, HE, "Ben.", like=last)
        check(f"the unfinished order waits as a whole: {first=}", not orders(s, .2) and not s.piece[0] and s.onlyhis.waiting and words.clean(s.onlyhis.waiting[0]) == words.clean("Send the draft to Ben."), (s.piece, s.told))
        says(s, HE, "Hey Terp.", .6)
        got = orders(s, .4)
        check("the phrase releases the whole, once", len(got) == 1 and words.clean(got[0]) == words.clean("Send the draft to Ben."), got)
    for alone in (True, False):
        for first, addition in (("Set a timer for ten minutes.", "Actually make it thirty."), ("Open the file.", "And delete it.")):
            s = session(alone)
            says(s, HE, first, like=.38)
            if not alone: deliver(s, first)
            says(s, HE, addition)
            if not alone: deliver(s, addition)
            got = orders(s, .3)
            check(f"his addition does not authorise an uncertain start: {alone=} {first}", all(words.clean(x) == words.clean(first) for x in got) and not (s.going and s.going.added) and s.onlyhis.waiting and words.clean(s.onlyhis.waiting[0])[-len(words.clean(addition)):] == words.clean(addition), (got, s.going and s.going.added, s.told))
    s = session(False); s.ears.talking = False
    says(s, HE, "Open the folders.")
    deliver(s, "Open the folder.")
    got = orders(s, .5)
    check("a harmless standalone shortcut heard a little differently is not two orders", len(got) == 1 and "folder" in got[0] and not s.onlyhis.waiting, (got, s.told))
    s = session(False); s.ears.talking = False
    s.onlyhis.moments.append(onlyhis.Moment(P() - 2, P() - 1, "Send the draft to Ben.", None, "his"))
    deliver(s, "Send the draft to Kim.")
    check("a different recipient needs evidence of its own", not orders(s, .2) and s.onlyhis.waiting, s.told)
    s = session(False); s.active = "Delete the file"; s.verdict = lambda p, text: words.verdict(text)
    s.pending = dict(what="Delete the file", done=threading.Event())
    deliver(s, "Yes.")
    check("an unproved yes is neither an answer nor an order to replay", not s.pending["done"].is_set() and not s.onlyhis.waiting, s.told)
    s = session(False); s.ears.talking = False
    s.onlyhis.moments.append(onlyhis.Moment(P() - 2, P() - 1, "Delete this.", None, "his"))
    deliver(s, "Delete this."); first = orders(s, .1)
    deliver(s, "Delete this.")
    check("a new turn cannot borrow the voice of an identical earlier one", len(first) == 1 and not orders(s, .1), first)
    s = session(); s.ears.failed = "not listening"
    check("no assurance without a working listener", "Only your voice" not in s.onlyhis.asked("Only listen to me."))
    s = session(); s.ears.whose = None
    check("no assurance when the listener does not pass its sound to the gate", "Only your voice" not in s.onlyhis.asked("Only listen to me."))
    from unittest.mock import patch
    s = session()
    def broken(sound): raise RuntimeError("provider failed during inference")
    with patch.object(hisvoice, "network", return_value=broken):
        check("loading a session is not proof it can run", "Only your voice" not in s.onlyhis.asked("Only listen to me."))
    check("the listener can recover", "Only your voice" in s.onlyhis.asked("Only listen to me."))
    s = working(); s.going.ended = P() - words.QUIET - .1
    s.terppilot.provisional = None
    s.went_on(s.going, dict(do="open", app="notepad"))
    check("the first step can still be taken back during the correction window", s.terppilot.provisional is not None)
    for alone in (True, False):
        text = "Send the draft and set a timer for ten minutes."
        s = session(alone)
        says(s, HE, text, like=.38)
        if not alone: deliver(s, text)
        says(s, SHE, "Yes.")
        says(s, HE, "Yes.", like=.38)
        check(f"only his yes may release the waiting order: {alone=}", not orders(s, .1) and len(s.told) == 1)
        says(s, HE, "Don't send it!")
        says(s, HE, "Yes.")
        check("his yes reaches the queue", until(lambda: not s.jobs.empty()))
        if not s.jobs.empty():
            _, _, talk, _ = s.jobs.queue[0]
            b = s.terppilot.bars
            b.new_order(talk.replay, text)
            b.new_order(talk.replay, "Send the draft", part=True)
            b.told()
            try: b.let_out({"send"}, "send", 1)
            except bars.Said: blocked = True
            else: blocked = False
            check("the veto survives replay, but does not take the timer out", blocked and not b.off("set a timer for ten minutes."))
        says(s, HE, "Yes.")
        check(f"just the held order, once: {alone=}", orders(s, .3) == [text])
        s = session(alone)
        says(s, HE, text, like=.38)
        if not alone: deliver(s, text)
        s.active = "Edit the report"
        says(s, SHE, "Stop.")
        check("stop drops everything held", not s.onlyhis.waiting and s.terppilot.halted)
        s.active = None
        says(s, HE, "Yes.")
        check("a late yes cannot replay it or become another job", not orders(s, .3))
        s = session(alone)
        says(s, HE, text, like=.38)
        if not alone: deliver(s, text)
        says(s, HE, "No.")
        if not alone: deliver(s, "No.")
        says(s, HE, "Open the calculator.")
        if not alone: deliver(s, "Open the calculator.")
        until(lambda: not s.jobs.empty())
        got = orders(s, .3)
        check("his no belongs to the question, not his next order", got == ["Open the calculator."], got)
    for stopped in (True, False):
        s = session(False)
        says(s, HE, text, like=.38)
        if stopped: deliver(s, text)
        else: s.on_voice("heard", dict(text=text, final=True))
        if stopped: says(s, SHE, "Stop.")
        else: says(s, HE, "Yes.")
        first = orders(s, .4)
        deliver(s, text)
        says(s, HE, "Yes.")
        got = orders(s, .5)
        check(f"a delayed handoff cannot ask again or replay: {stopped=}", first == ([] if stopped else [text]) and not s.onlyhis.waiting and not got, (first, got))
        says(s, HE, text)
        deliver(s, text)
        got = orders(s, .6)
        check("the same words, spoken again in his voice, still count", got == [text], got)
    if "pieces" in sys.argv:
        print("all good" if not bad else f"{bad} BAD"); sys.exit(bool(bad))

# ---- a stop
if "stops" in sys.argv:
    def runs(s):
        s.active = "Write the report"; s.stops, s.holds = [], []; s.stop = lambda *a, **k: s.stops.append(1) or setattr(s, "active", None); s.terppilot.hold = lambda *a, **k: s.holds.append(1) or True; s.terppilot.release = lambda *a: None; s.terppilot.halted = False; return s
    s = runs(session()); says(s, HE, "Stop.", .5); check("his stop ends it at once", s.stops)
    s = runs(session()); says(s, SHE, "Stop.", .5); check("hers ends it without a second request", s.stops == [1] and not s.holds and not s.told, (s.stops, s.told))
    for text in ("Stop.", "Stop the job.", "Stop it right now."):
        s = runs(session()); says(s, HE, text, .8, like=.05); check(f"hoarse, he sounds like somebody else: the first stop counts: {text}", s.stops == [1] and not s.holds, (s.holds, s.stops))
    s = runs(session()); says(s, HE, "Stop.", .5, like=.45); check("a bare stop is short, and nearly his is enough", s.stops)
    s = runs(session()); says(s, HE, "Stop the job.", .9, like=.38); check("an uncertain stop ends it immediately", s.stops == [1] and not s.holds and not s.told)
    s = runs(session()); says(s, SHE, "No, leave it, I'll do it later."); check('"No, leave it" to somebody else ends nothing', not s.stops)

    def job():
        s = runs(session()); s.active = "Open the budget and change the rent to 1200, then save it and send the budget to Ben"; s.forbidden = []; s.forbid = lambda text, *a, **k: s.forbidden.append(text) if words.forbids(text)[0] else None; return s
    for text in ("Wait, don't save it.", "Leave the save out.", "Wait.", "No.", "No, not that one.", "Not to Ben!", "No, that's the wrong file."):
        s = job(); s.speakers.sounding = P(); says(s, HE, text, like=.05); check(f"in a voice taken for another one the job is held or the step forbidden: {text}", s.holds and (s.terppilot.bars.held or not words.forbids(text)[0]), (s.holds, s.forbidden))
        s = job(); says(s, HE, text, like=.38); a = bool(s.holds), bool(s.forbidden), orders(s, 1.5); s = job(); s.speakers.sounding = P(); says(s, HE, text, like=.38); b = bool(s.holds), bool(s.forbidden), orders(s, 1.5); check("  not surely his, over a video: the same as without one", a == b, (a, b))
    s = job(); says(s, HE, "No, that's the wrong file.", like=.05); time.sleep(1.8); says(s, HE, "Wait.", like=.05); check("  said once more the hold begins anew", len(s.holds) == 2 and s._stop_doubt, s.holds)
    # a stop or a "don't" never runs out by silence: what it was about stays out until HE says so. The real bars.py, and the real hold
    def out(s):
        """Which steps would be held back now?"""
        got = []
        for kind in bars.KINDS:
            try: s.terppilot.bars.heed({kind})
            except bars.Said: got.append(kind)
        return got
    def barred(text, like, plays=False, video=1e9):
        s = session(); s.active = "Open the budget and change the rent to 1200, then save it and send the budget to Ben"; s.stops, s.freed = [], []; s.stop = lambda *a, **k: s.stops.append(1) or setattr(s, "active", None)
        s.terppilot.bars = bars.Bars(); s.terppilot.halted = False; s.terppilot.hold = lambda *a, **k: True; s.terppilot.release = lambda *a: s.freed.append(1); s.speakers.sounding = P() if plays else -1e9; says(s, HE, text, like=like); return s
    ALL = ["save", "send", "delete"]
    waits_ = []
    for text, kinds in (("Don't send it!", ["send"]), ("Wait, don't save it.", ["save"]), ("Don't delete that.", ["delete"]), ("Stop the job.", ALL), ("Stop it right now.", ALL), ("Cancel that.", ALL), ("Don't save it. Send it instead.", ["save"])):
        for like in (.05, .38):
            for plays in (False, True): waits_.append((text, like, plays, kinds, barred(text, like, plays)))
    time.sleep(6.5)
    for text, like, plays, kinds, s in waits_:
        s.terppilot.bars.told(); check(f"six seconds of silence behind {text!r} at {like}{', over a video' if plays else ''}: it stays out", s.stops or out(s) == kinds, (out(s), s.stops))
    s = barred("Don't send it!", .05); line = [m["text"] for m in s.pushed if m["t"] == "note"]; out(s); out(s); check("  one line says what was left out", sum("Sending was left out" in m.get("text", "") for m in s.pushed) == 1, s.pushed)
    says(s, HE, "Now send it.", like=.38); check("  nobody lifts it who is not surely he", out(s) == ["send"]); says(s, SHE, "Go on."); check("  nor she", out(s) == ["send"]); says(s, HE, "Now send it."); check("  he does", out(s) == [], out(s))
    s = barred("Don't send it!", .05); says(s, HE, "Hey Terp, go on."); check("  or with his phrase", out(s) == [] and not s._stop_doubt, out(s)); s = barred("Don't send it!", .05); until(lambda: s.asks); s.onlyhis.goes_on(); check("  or with a click, for which there is a card", out(s) == [] and s.asks and s.asks[0][2]["press"], s.asks)
    s = barred("No, leave it, I'll do it later.", .05); check("  but talk that only sounds like it bars nothing for good", out(s) == [], out(s))
    s = job(); says(s, SHE, "Set a timer for ten minutes."); check("  an order of somebody else holds nothing", not s.holds and orders(s) == [])
    print("all good" if not bad else f"{bad} BAD"); sys.exit(bool(bad))

# ---- words without a voice to judge are never surely his, whatever is missing
if "unheard" in sys.argv:
    def bare(alone=False, words_="Don't send it!"):
        s = session(alone); s.active = "Save it and send the budget to Ben"; s.terppilot.bars = bars.Bars(); s.terppilot.halted = False; s.terppilot.hold = lambda *a, **k: True; s.terppilot.release = lambda *a: None; s.bar(words_, P() - 3); return s
    def passes_on(s, text): SAYS.update(now=None); s.on_voice("heard", dict(text=text, final=True)); s.on_voice("handoff", dict(id="1", text=text, talk=[]))
    for why in ("no sound", "no network", "sound of nobody"):
        hisvoice.fault = "gone" if why == "no network" else ""; loud = [(P(), np.full(512, 900, "<i2").tobytes()) for _ in range(40)]
        s = bare(); s.usual = [] if why == "no sound" else loud; passes_on(s, "Now send it."); check(f"the service is first, {why}: 'Now send it.' lifts nothing", set(s.terppilot.bars.held) == {"send"} and orders(s, 1) == [], s.terppilot.bars.held)
        s = session(False); s.usual = [] if why == "no sound" else loud; passes_on(s, "Delete the last paragraph."); check("  an order waits and he is asked", orders(s, 1.5) == [] and s.told, s.told)
        s = session(False); s.usual = [] if why == "no sound" else loud; passes_on(s, "What time is it in Tokyo?"); check("  a question does not", orders(s) != [])
        s = bare(True); s.forbid("Now send it.", P()); check("  nor lifts it here without a phrase of the ears", set(s.terppilot.bars.held) == {"send"}); s.onlyhis.woke = "unsure"; s.forbid("Now send it.", P(), who="phrase"); check("  nor behind the start phrase in a voice not surely his", set(s.terppilot.bars.held) == {"send"})
        s.forbid("Now send it.", P(), who="typed"); check("  typed it does", not s.terppilot.bars.held, s.terppilot.bars.held)
    hisvoice.fault = ""; s = bare(); s.ears.talking = False; late = threading.Timer(.5, lambda: s.onlyhis.moments.append(onlyhis.Moment(P() - 1.5, P(), "Now send it.", (by(HE), 1.5), "his"))); late.start(); passes_on(s, "Now send it."); check("this PC reads it half a second later, and it was he: lifted", not s.terppilot.bars.held, s.terppilot.bars.held)
    s = bare(True); says(s, HE, "Hey Terp, go on.", like=.38); check("the start phrase in a voice not surely his lifts nothing: a click does", set(s.terppilot.bars.held) == {"send"}, s.terppilot.bars.held)

    A, B = "Set a timer for ten minutes.", "Delete the last paragraph."
    def turn_of(*said, text=A + " " + B):
        """What the brain gets when these phrases were heard here and the voice service makes one turn of them."""
        s = session(False); s.usual = []; SAYS.update(now=None); now = P(); s.ears.talking = False
        for n, (who, words_) in enumerate(said): s.onlyhis.moments.append(onlyhis.Moment(now - 3 * (len(said) - n), now - 3 * (len(said) - n) + 2, words_, None if who == "unheard" else (by(HE), 2.0), "unsure" if who == "unheard" else who))
        passes_on(s, text); return orders(s, 1.5), s.told
    got = turn_of(("his", A), ("his", B)); check("a turn of two phrases, both his: done", len(got[0]) >= 1 and "timer" in str(got[0]) and not got[1], got)
    for who in ("other", "unsure", "unheard"):
        got = turn_of(("his", A), (who, B)); check(f"his words and then {who}: nothing of the turn, and he is asked", got[0] == [] and got[1], got)
        got = turn_of(("his", A), (who, B), text="Set a timer for ten minutes and delete the last paragraph."); check("  also run together", got[0] == [] and got[1], got)
        got = turn_of((who, B), ("his", A), text=B + " " + A); check("  and the other way round", got[0] == [] and got[1], got)
    for one, two in (("Send the draft to", "Ben."), ("Delete the", "folder."), ("Open the notes and delete", "everything.")):
        for who in ("other", "unsure", "unheard"): got = turn_of(("his", one), (who, two), text=one + " " + two); check(f"one word of it is {who}: {one} | {two}", got[0] == [] and got[1], got)
        got = turn_of(("his", one), text=one + " " + two); check("  nobody was heard to say it", got[0] == [] and got[1], got)
        got = turn_of(("his", one), ("his", two), text=one + " " + two); check("  both his: done", got[0] and not got[1], got)
    got = turn_of(("his", A), ("his", A), text=A); check("he says the same twice", got[0] and not got[1], got)
    got = turn_of(("his", "Delete last paragraph."), text=B); check("a small word more is no matter", got[0] and not got[1], got)
    got = turn_of(("other", "Dinner is at seven."), ("his", A), ("other", "Are you coming?"), text=A); check("others talk before and behind his order, and none of it is in the turn: done", got[0] and not got[1], got)
    got = turn_of(("his", A)); check("the service has an order more than was heard here", got[0] == [] and got[1], got)
    got = turn_of(("his", "Set the timer for 10 minutes, please.")  , text=A); check("  written down a little differently it is his", got[0] and not got[1], got)
    print("all good" if not bad else f"{bad} BAD"); sys.exit(bool(bad))

s = session(); says(s, HE, "Set a timer for ten minutes."); check("his order is done", orders(s) == ["Set a timer for ten minutes."])
s = session(); says(s, SHE, "Dinner is at seven, call your mother."); says(s, SHE, "What time is your appointment tomorrow?"); check("somebody else's is not, and nobody is asked", orders(s) == [] and not s.told, s.told)
says(s, HE, "What time is it?"); check("  and his next one is", orders(s) == ["What time is it?"])
s = session(); says(s, HE, "Set a timer for ten minutes.", like=.38); check("not surely his: it waits, and he is asked once", orders(s) == [] and len(s.told) == 1 and "yes" in s.told[0], s.told); check("  a click lets it through as well", s.asks and s.asks[0][2]["press"])
says(s, HE, "Hey Terp.", .6); check("  his phrase lets it through", orders(s) == ["Set a timer for ten minutes."])
says(s, HE, "Delete the last paragraph.", like=.38); check("  the next one waits too, and he is not told aloud again", orders(s, 1.5) == [] and len(s.told) == 1); says(s, HE, "Hey Terp, what time is it?"); got = orders(s); check("  a new request in his voice replaces the old one", len(got) == 1 and got[0].lower().endswith("what time is it?"), got)
s = session(); says(s, HE, "Open the browser.", like=.38); check("even opening something waits for his yes", not orders(s, .3) and s.onlyhis.waiting and len(s.told) == 1)
s = session(); s.yes = True; says(s, HE, "Set a timer for ten minutes.", like=.38); check("he clicks: done", orders(s) == ["Set a timer for ten minutes."])
s = session(); says(s, SHE, "Hey Terp, set a timer for five minutes."); got = orders(s); check("the phrase alone gives her no orders and nothing is learned from her", not got and s.onlyhis.voices.says((by(SHE), 2.0)) == "other", got)

s = session(); says(s, HE, "What time is it?"); orders(s, 1.5); s.turn_here("Delete the last paragraph.", P() - 1, P()); check("a phrase of which nobody said whose it was waits as well", orders(s) == [] and s.told, s.told)

for no in ("Forget it.", "Never mind.", "Stop.", "Cancel that.", "No.", "What time is it?", "Open the browser."):
    s = session(); says(s, HE, "Delete all my old notes.", like=.38); orders(s, 1); says(s, HE, no); orders(s, 1); says(s, HE, "Hey Terp.", .6); got = orders(s, 1.5); check(f"an order that waited is gone after: {no}", not any("Delete" in x for x in got) and not s.onlyhis.waiting, got)
s = session(); s.yes = False; says(s, HE, "Delete all my old notes.", like=.38); orders(s, 1); s.yes = None; says(s, HE, "Hey Terp.", .6); got = orders(s, 1.5); check("  and after a no on its card", not any("Delete" in x for x in got), got)

# ---- nobody is known yet
s = session(known=False); says(s, SHE, "Dinner is at seven, call your mother."); check("ByVoice's case: she speaks first in his first call. Nothing is done, and one question", orders(s) == [] and s.told == ["I don't know your voice yet. Say Hey Terp, and I do it."], s.told); check("  and she was not learned", not s.onlyhis.voices.known())
says(s, HE, "Set a timer for ten minutes."); orders(s); says(s, HE, "Hey Terp.", .6, hands=1.0); check("  he says his phrase with his hand on the PC: done, and now he is known", orders(s) == ["Set a timer for ten minutes."] and s.onlyhis.voices.says((by(HE), 2.0)) == "his", s.onlyhis.voices.people)
says(s, SHE, "Okay, send her a message then."); says(s, HE, "Rename the file to summary."); check("  from then on he orders and she does not", orders(s) == ["Rename the file to summary."] and len(s.told) == 1, s.told)
s = session(known=False); says(s, SHE, "Dinner is at seven, call your mother."); orders(s); says(s, HE, "Set a timer for ten minutes."); says(s, HE, "Hey Terp.", .6); got = orders(s); check("his phrase right behind his order means that order, and not the one of hers that waits", got == ["Set a timer for ten minutes."], got)
s = session(known=False); says(s, HE, "What is the weather tomorrow?"); check("what only asks is never questioned", orders(s) == ["What is the weather tomorrow?"] and not s.told)
s = session(known=False); s.active = "Tidy the desk"; SAYS.update(now=(by(HE), 2.0), hands=1.0); s.onlyhis.by_phrase(np.zeros(1600), False, s.onlyhis.hands()); check("nothing is learned while this program itself is at work: Windows counts its keys too", not s.onlyhis.voices.known())
s = session(known=False); SAYS.update(now=(by(HE), 2.0), hands=1.0); s.onlyhis.by_phrase(np.zeros(1600), False, s.onlyhis.hands()); check("  with his hand on the PC and nothing at work it is", s.onlyhis.voices.known())
s = session(known=False); s.onlyhis.by_phrase(np.zeros(1600), True, s.onlyhis.hands()); check("nor while this PC plays or talks", not s.onlyhis.voices.known())

s = session(); s.speakers.sounding = P(); says(s, HE, "Is it good?", like=.38); check("a video talks, and it is not surely he: not even a question", orders(s) == [] and not s.told); s.speakers.sounding = P(); says(s, HE, "What time is it?"); check("  his own over the video is answered", orders(s) == ["What time is it?"])

# ---- louder, softer
s = session(); s.near = .06; says(s, HE, "Set a timer for ten minutes.", like=.2, level=.2); check("he shouts, and nobody sounds like himself then: asked once, not dropped", orders(s) == [] and len(s.told) == 1 and len(s.asks) == 1, s.told)

# ---- with a voice service: its words come a second later
def service(s, text, final=True): s.on_voice("heard", dict(text=text, final=final)); s.on_voice("handoff", dict(id="1", text=text, talk=[]))
s = session(False); s.heard_from = P(); says(s, SHE, "Remind me at seven to call my mother."); service(s, "Remind me at seven to call my mother."); check("live voice: hers is not acted on when the service passes it on", orders(s) == [])
says(s, HE, "Set a timer for ten minutes."); service(s, "Set a timer for 10 minutes."); got = orders(s); check("  his is, once", len(got) == 1 and "timer" in got[0], got)
s = session(False); says(s, SHE, ""); service(s, "Send everybody on the list a message that says the party is off and book the table for nine people instead"); check("  a long one of hers, of which this PC has no words", orders(s) == [])
s = session(False); says(s, SHE, "Dinner is at seven, call your mother."); says(s, HE, "Rename the file to summary."); service(s, "Dinner is at seven, call your mother. Rename the file to summary."); check("  both in one turn of the service: nothing of it, and he is asked", orders(s) == [] and any("Say Hey Terp" in x for x in s.told), s.told)
s = session(False); says(s, HE, "Delete the last paragraph.", like=.38); service(s, "Delete the last paragraph."); check("  not surely his: it waits", orders(s) == [] and any("Say Hey Terp" in x for x in s.told), s.told)

s = session(False); real = hisvoice.place; s.ears.talking = True; tone = lambda level, long: (np.random.default_rng(1).normal(0, level, int(16000 * long)) * 32767).astype("<i2")
def heard(*parts): s.usual = [(P(), x.tobytes()) for level, long in parts for x in np.split(tone(level, long), range(512, int(16000 * long), 512))]
hisvoice.place = lambda x: (by(HE if np.sqrt((x ** 2).mean()) > .03 else SHE), 1.5) if len(x) else None
heard((.0005, 2), (.05, 1.5), (.0005, 1), (.015, 1.5), (.0005, .8)); service(s, "Remind me at seven to call my mother."); check("  the service is faster than this PC can read: hers is known by its sound", orders(s) == [])
heard((.0005, 2), (.015, 1.5), (.0005, 1), (.05, 1.5), (.0005, .8)); service(s, "Set a timer for ten minutes."); got = orders(s); check("  and his too", got == ["Set a timer for ten minutes."], got)
service(s, "Delete the last paragraph."); check("  the old sound is not another request", not orders(s, .25) and s.onlyhis.waiting, s.told)
s.ears.talking = False; heard((.0005, 2), (.05, 1.5), (.0005, 1), (.015, 1.5), (.0005, .8)); service(s, "Save it as a new file."); check("  this PC could make nothing of what she said, and the service could: not acted on", orders(s) == []); s.ears.talking = True
heard((.0005, 2), (.05, 1.5), (.0005, .8), (.015, .4)); service(s, "Rename the file to summary."); got = orders(s); check("  also when she begins to talk behind him", got == ["Rename the file to summary."], got); hisvoice.place = real

# ---- somebody else who may
s = session(); s.yes = True; says(s, HE, "Let Anna give orders too."); check('"let Anna give orders too" needs a click, and then her three sentences', until(lambda: s.onlyhis.reading) and s.asks[0][2]["press"] is True, s.asks)
for one in onlyhis.SENTENCES: says(s, ANNA, one)
check("  she is known, and may order", s.onlyhis.voices.names() == ["Anna"] and onlyhis.wants["orders"] == "added"); says(s, ANNA, "Set a timer for ten minutes."); says(s, SHE, "Delete the last paragraph."); check("  she and nobody else", orders(s) == ["Set a timer for ten minutes."])
s = session(); s.yes = None; says(s, HE, "Let Anna give orders too."); time.sleep(.3); check("  without the click nothing begins", not s.onlyhis.reading)
s = session(); s.onlyhis.reading = dict(name="Anna", got=[], until=P() + 60); [says(s, HE, one) for one in onlyhis.SENTENCES]; check("  and he cannot read for her", not s.onlyhis.voices.names())
s = session(); says(s, HE, "Forget my voice."); check('"forget my voice" does', until(lambda: s.told) and not s.onlyhis.voices.known(), s.told)
onlyhis.wants["orders"] = "me"

# ---- a yes is as strict as before
s = session(); s.verdict = lambda p, text: words.verdict(text); s.pending = dict(what="Delete the file", done=Fake(is_set=lambda: False)); m = s.onlyhis.phrase; SAYS["now"] = (by(HE), 1.0); s.whose.heard([np.zeros(1600, np.float32)], "Yes.", 1.0, 2.0, .08); check("a yes to a card is left to its own rules, also in his voice", m("Yes.", 1.0, 2.0) is False)

# ---- behind the start phrase, while this PC plays something
import wake
def behind(who, plays, *, follows=False):
    """He says "Hey Terp", and then these words are heard. Do they become a request?"""
    s = session(); s.state, s.ran = "idle", []; s.speakers.sounding = P() if plays else -1e9; s.speakers.required = False; s.written = lambda text, *a, **k: s.ran.append(text); s.log = lambda *a, **k: None; s.ears.keep = lambda *a: None; s.adds_behind = lambda *a: False
    s.wake = w = wake.Wake.__new__(wake.Wake); w.s, w.hung_up, w.mode, w.told, w.own_phrase, w.request = s, 0.0, "said", "Hey Terp", "Hey Terp", Fake(); w.fresh(); w.at, w.began = P(), P() - 2; w.quiet = 0
    voice, words_ = np.full(512, 1., np.float32), np.full(512, 2., np.float32); w.caller, w.lead_in, w.sounded = [voice] * 20, 20, [voice] * 20 + [words_] * 60; real = hisvoice.place
    if follows:
        w.lead_in, w.sounded = 0, [words_] * 60
    hisvoice.place = lambda x: (by(HE), .7) if x.max() < 1.5 else (by(who), 2.0)
    try: w.hand("Send everybody the file."); until(lambda: s.ran, .5); return s.ran
    finally: hisvoice.place = real
check("a video talks on behind his phrase: no request", behind(SHE, True) == []); check("  only his own words count even with nothing playing", behind(HE, True) and not behind(SHE, False) and behind(HE, False))
check("the next phrase does not inherit Hey Terp", not behind(SHE, False, follows=True) and behind(HE, False, follows=True))

# ---- the network itself
import importlib; importlib.reload(hisvoice); t = np.arange(32000) / 16000
def vowel(high, forms): return sum(np.sin(2 * np.pi * high * k * t + k) * sum(np.exp(-((high * k - f) / 130) ** 2) for f in forms) for k in range(1, 40)).astype(np.float32) * (np.sin(2 * np.pi * 2.5 * t) > -.6) * .05
a, b, c = (hisvoice.place(x) for x in (vowel(110, (600, 1100, 2500)), vowel(112, (610, 1090, 2480)), vowel(230, (850, 1900, 3100)))); check("the file is there and runs: two alike sounds are nearer than two that are not", a and a[0].shape == (192,) and a[0] @ b[0] > a[0] @ c[0], a and (a[0] @ b[0], a[0] @ c[0]))
check("a click is no voice", hisvoice.place(np.r_[np.zeros(4000), np.ones(100), np.zeros(4000)].astype(np.float32) * .5) is None)
at = P(); [hisvoice.place(vowel(110, (600, 1100, 2500))) for _ in range(5)]; print(f"INFO 2 s of voice: {200 * (P() - at):.0f} ms")
real = hisvoice.SHA; hisvoice.SHA = "0" * 64; hisvoice.network.cache_clear(); check("another file in its place is not used, and it says so", "not the file" in hisvoice.lacks() and hisvoice.place(vowel(110, (600, 1100, 2500))) is None)
hisvoice.place = lambda sound: hisvoice.lacks() and None
s = session(); says(s, HE, "Call your mother."); check("  nobody is surely he then: what changes something waits, and he hears why", orders(s) == [] and any("can't tell voices apart" in x for x in s.told))
s = session(); says(s, HE, "What time is it in Tokyo?"); check("  a question is answered as ever", orders(s) != [])
s = session(); check("  no promise that only his voice counts, and nothing is learned", "Only your voice" not in s.onlyhis.asked("Only listen to me.") and "can't learn" in s.onlyhis.asked("Learn my voice.") and not s.asks); onlyhis.wants["orders"] = "me"
hisvoice.SHA = real; check("  with the right file back it works again, without a new start", hisvoice.lacks() == "" and "Only your voice" in s.onlyhis.asked("Only listen to me."))
print("all good" if not bad else f"{bad} BAD"); sys.exit(bool(bad))
