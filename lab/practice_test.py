"""The first two minutes: the lesson, and that nothing said in it reaches anything real. The real session with stand-ins for the voice and the hands. No window, no sound, no model.

    python lab/practice_test.py
"""
import json, os, re, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
os.environ.setdefault("TERPPILOT_DATA", tempfile.mkdtemp(prefix="practice-"))
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import app, hello, outside, rehearsal
from rehearsal import Lesson, TEXT
from pilot_fixture import recording
now, bad, count = time.perf_counter, [], 0
hello.online, hello.slow, hello.agents = lambda: True, lambda: False, lambda: True


def check(name, ok, seen=""):
    global count
    count += 1; print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True); ok or bad.append(name)


def until(test, wait=3):
    end = time.time() + wait
    while not (r := test()) and time.time() < end: time.sleep(.01)
    return r


# ---- the lesson -------------------------------------------------------------------------
def told(*said, typed=False):
    one = Lesson(); return one, [one.hear(x, typed) for x in said]


WAY = ("Write hello there.", "No, make that hello Sam.", "Send it.", "Yes.", "Keep scrolling up.", "Stop.")


def lesson():
    one, acts = told(*WAY)
    check("talks, corrects, approves and stops, in the words of every day", acts == ["wrote", "changed", "asks", "sent", "scrolls", "stopped"] and one.step == "over" and one.sent == ["Hello Sam"], (acts, vars(one)))
    one = Lesson(); seen = []
    for _ in range(9):
        say = TEXT["steps"][one.step]["say"].strip("\u201c\u201d"); seen.append(one.step)
        if one.step == "over": break
        one.hear(say)
    check("whoever says only what stands there gets to the end", seen == ["write", "fix", "send", "yes", "scroll", "stop", "over"], seen)
    check("nobody is taught words that he will never say", not re.search(r"practi[sc]e \w", " ".join(TEXT["steps"][s]["say"] for s in TEXT["steps"])))
    for said, want in (("Say write hello there", "Hello there"), ("right, hello there", "Hello there"), ("Terp, write good morning, how are you?", "Good morning, how are you?"), ("please write see you at ten", "See you at ten"), ("type hello", "Hello")):
        one, acts = told(said); check(f"his own words count: {said}", acts == ["wrote"] and one.draft == want, one.draft)
    for said, want in (("change it to good evening", "Good evening"), ("no, hi Sam", "Hi Sam"), ("no, make that, High Sam.", "Hi Sam"), ("actually make it see you soon", "See you soon"), ("I meant hi Sam", "Hi Sam"), ("write hi Sam", "Hi Sam")):
        one, acts = told("write hello there", said); check(f"a correction: {said}", acts[-1] == "changed" and one.draft == want and one.step == "send", (acts, one.draft))
    check("what sounds the same is shown as he said it", [rehearsal.meant(x) for x in ("Right hello there.", "right, hello there", "No, make that high Sam.", "Make the hello Sam.", "Right.", "Turn right here")] == ["Write hello there.", "write, hello there", "No, make that hi Sam.", "Make that hello Sam.", "Right.", "Turn right here"], rehearsal.meant("Right hello there."))
    for said in ("no, not that", "no, don't", "no, don\u2019t change it", "actually, leave it", "actually, no, leave it", "sorry, keep it", "No. Thank you."):
        one, acts = told("write hello there", said); check(f"no new message: {said}", one.draft == "Hello there" and "changed" not in acts and "corrected" not in one.did, (acts, one.draft))
    one, acts = told("write hello there", "Actually, send it."); check("actually, send it: that is the order, and not the message", acts == ["wrote", "asks"] and one.draft == "Hello there", (acts, one.draft))
    one, acts = told("write hello there", "write hello there"); check("the same words once more correct nothing", one.step == "fix", vars(one))
    one, acts = told("write hello there", "make it shorter"); check("what needs a model is not written down as if it were the message", one.draft == "Hello there" and one.note, vars(one))
    for said in ("", "um", "sure?", "send what?", "hmm, wait... yes?", "he said yes", "open YouTube", "I do not know"):
        one, acts = told(*WAY[:3], said); check(f"no yes: {said!r}", not one.sent, (acts, vars(one)))
    one, acts = told(*WAY[:3], "No."); check("no sends nothing, and it can be asked for again", acts[-1] == "left" and not one.sent and one.draft and one.step == "send" and one.hear("send it") == "asks" and one.hear("yes") == "sent", (acts, vars(one)))
    one, acts = told(*WAY[:4], "yes", "yes"); check("one yes is one message", one.sent == ["Hello Sam"], one.sent)
    one, acts = told(*WAY[:3], "yes", "yes, send it", typed=True); check("a typed yes is none, as everywhere", not one.sent and one.card, vars(one))
    one, _ = told(*WAY[:3]); check("a yes that began before the card stood there is none", one.hear("yes", late=True) == "" and not one.sent)
    one, acts = told(*WAY[:3], "stop"); check("stop at the card is a no", not one.sent and not one.card, vars(one))
    one, acts = told("yes", "send it", "stop", "delete my files", "open YouTube"); check("what is not in the lesson does nothing and says so", acts == [""] * 5 and one.note and not one.did, (acts, vars(one)))
    one, acts = told("write hi and send it", "yes", "write hello", "no, make that hi", "keep scrolling", "stop"); check("in another order it still asks for all four, and ends", one.step == "over", (acts, vars(one)))
    for n in range(len(WAY)):
        one, _ = told(*WAY[:n]); one.hear("start over"); check(f"start over after {n}", one.step == "write" and not (one.draft or one.sent or one.did or one.card or one.rolling), vars(one))
        one, acts = told(*WAY[:n], "close practice"); check(f"close after {n}", acts[-1] == "close", acts)
    for text, want in (("Let me practise.", 1), ("let me practice", 1), ("can I practice", 1), ("open practice please", 1), ("practice makes perfect", 0), ("let me practise my French", 0), ("let me practise and send mail", 0), ("write let me practise", 0)):
        check(f"{'opens it' if want else 'does not'}: {text}", bool(rehearsal.command(text)) == bool(want))
    page = (HERE.parent / "src/ui/practice.html").read_text("utf-8")
    texts = [x.strip() for x in re.findall(r">([^<>{}]+)<", page.split("<body>")[1].split("<script>")[0]) if x.strip()]
    check("no words of its own in the page: all of them are in TEXT", texts == [], texts)


# ---- the door ---------------------------------------------------------------------------
def session(kind="local", ears=True, live=True):
    alone = kind == "local"; s = app.Session.__new__(app.Session); s.pushed, s.told, s.logged = [], [], []
    s.speakers, s.whose = Fake(others=lambda: False, surely=lambda *a: False, theirs=lambda *a: False, above=lambda *a: None, on=False), Fake(doubt=lambda *a: "", clicked=lambda *a: None)
    s.push, s.log, s.ringing, s.logs, s.data = lambda **m: s.pushed.append(m), lambda *a, **k: s.logged.append((a, k)), False, Path("."), Path(os.environ["TERPPILOT_DATA"])
    s.voice = Fake(say=s.told.append, know=lambda t: None, kind=kind, hush=lambda: None, go_on=lambda: None, sure=True)
    s.terppilot = recording(coming=lambda: None, has_read=lambda: False, halted=False, sent=0, brain=Fake(long=10 ** 9, drop=lambda: False, slow=False, reads_ahead=True), window=None, card={}, live_task=None)
    s.jobs, s.pending, s.answered, s.active, s.state, s.epoch, s.alone, s.outcome, s.asked, s.asking = outside.Jobs(), None, 0.0, None, "live" if live else "idle", 1, alone, None, (0.0, 0.0), threading.Lock()
    s.ears, s.lane, s.drafting, s.worker, s.timers = Fake(talking=False, since=0.0, level=.08, peak=.08, sure=None, model=1 if ears else None, up=Fake(is_set=lambda: True)), threading.RLock(), False, None, None
    s.desktop, s.quiet, s.moved, s.file, s.last, s.head, s.odd = Fake(front=0, current=lambda: None, installed=lambda: {"notepad": {}}), None, 0, None, None, None, {}
    s.host = Fake(busy=lambda: False, heard=lambda t: None, noted=lambda g, r: None, shown=0, doing=lambda t: False, awaits=lambda t: False, addons={}, around=lambda: "", s=s, engaged=False,
                  push=s.push, log=s.log, data=Path(tempfile.mkdtemp()), live=live, desktop=s.desktop, terppilot=s.terppilot, say=lambda *a, **k: None)
    s.host.addons["hello"] = hello.Hello(s.host); s.host.stop = lambda **k: s.host.addons["hello"].stop()
    s.forget(); s.opened = time.monotonic(); s.heard_from = 1.0; return s


def opened(**how):
    s = session(**how); s.host.addons["hello"].practise(); s.room.there(True, "Ctrl + Alt + L"); return s


def says(s, text, ago=.3):
    """The way his words come: this PC's ears alone, or beside a voice service, or that service alone."""
    time.sleep(.03); began, ended = now() - ago - .02, now() - ago; s.heard_from = began
    if s.alone: s.turn_here(text, began, ended)
    elif s.ears.model: s.here(text, began, ended); s.on_voice("handoff", dict(id="1", text=text, talk=[]))
    else: s.on_voice("heard", dict(text=text[:4], final=False)); s.on_voice("heard", dict(text=text, final=True)); s.on_voice("handoff", dict(id="1", text=text, talk=[]))


def reached(s): return [j[1] or getattr(j[3], "text", "") for j in list(s.jobs.queue)] + [m["text"] for m in s.pushed if m["t"] == "job"] + [s.piece[0]] * bool(s.piece[0]) + [s.trying] * bool(s.trying)
def state(s): return [m for m in s.pushed if m["t"] == "practice"][-1]
def shell(s): return [m["do"] for m in s.pushed if m["t"] == "shell"]


REAL = ("Open YouTube.", "Delete my files.", "Send the mail to Ada.", "Yes.", "Yes, do it.", "Stop.", "Type my password is hunter two.", "Set a timer for one minute.", "Hold on.", "Be quiet.", "Type everything I say.", "Good night.", "Undo that.", "Write hello there.", "No, make that hello Sam.", "What can you do?")
WAYS = dict(local=dict(kind="local"), service=dict(kind="chatgpt"), deaf=dict(kind="chatgpt", ears=False))


def door():
    for name, how in WAYS.items():
        for text in REAL:
            s = opened(**how); s.active = None; says(s, text); time.sleep(.01)
            check(f"{name}: with practice open it reaches nothing real: {text}", not reached(s) and s.epoch == 1 and not s.told and not s.dictation.on and s.state == "live" and not any(text.strip(".") in str(x) for x in s.logged), (reached(s), s.epoch, s.told, s.logged)); s.room.close()
    for text in REAL:
        s = opened(live=False); t = threading.Thread(target=s.written, args=(text,), daemon=True); t.start(); t.join(2)
        check(f"typed: {text}", not t.is_alive() and not reached(s) and s.epoch == 1, reached(s)); s.room.close()
    for name, how in WAYS.items():
        s = opened(**how); [says(s, x, 0) for x in WAY]; check(f"{name}: the whole lesson by voice", state(s)["step"] == "over" and state(s)["sent"] == ["Hello Sam"] and not reached(s), (state(s)["step"], state(s)["note"], reached(s)))
        check(f"{name}: then it is over, and the window stays", not s.practising and s.mode == "" and "close-practice" not in shell(s), (s.mode, shell(s)))
        s.room.until = now() - .2; s.closed = 0.0; says(s, "Open YouTube.", 0); check(f"{name}: and what he says is real again", until(lambda: "youtube" in " ".join(reached(s)).lower()), (reached(s), s.logged)); s.room.close()
        s = opened(**how); s.room.close(); s.room.until = now() - .2; says(s, "Open YouTube.", 0); check(f"{name}: closed in the middle, everything is real again", until(lambda: "youtube" in " ".join(reached(s)).lower()), (reached(s), s.logged))
    s = opened(); s.room.close(); began = now() - 1; s.turn_here("Delete my files.", began, now()); check("what he had begun to say before it closed is for nobody", not reached(s), reached(s))

    # it opens with his words, not behind the work that waits
    for name, how in WAYS.items():
        s = session(**how); s.active = "Fill in the form"; says(s, "Let me practise."); says(s, "Write hello there.", 0)
        check(f"{name}: his next words do not run past the window that is still opening", s.practising and s.room.lesson.draft == "Hello there" and not reached(s), (s.practising, reached(s))); s.room.close()
    s = session(live=False); s.written("let me practise"); check("typed, it opens as well, and nothing is left for a model", s.practising and "open-practice" in shell(s) and not reached(s), reached(s)); s.room.close()
    s = session(); s.mode = "hold"; says(s, "Let me practise."); check("said to somebody else it does not open", not s.practising)

    # a real question
    for name, how in WAYS.items():
        s = opened(**how); done = []; t = threading.Thread(target=lambda: done.append(s.approve("Delete the order")), daemon=True); t.start(); until(lambda: s.pending); time.sleep(.15); says(s, "Yes.", 0); says(s, "Yes, do it.", 0); s.written("yes"); time.sleep(.05)
        p = s.pending; check(f"{name}: a real question gets no yes from practice", p and not p["done"].is_set() and not done, done)
        check(f"{name}: it is not said aloud, the card says that it is real, and so does the window", not s.told and p["card"]["press"] == "practice" and until(lambda: state(s)["step"] == "real"), (s.told, p["card"].get("press"), state(s)["step"]))
        s.clicked(True, "another"); check(f"{name}: nor from a click on another card", not p["done"].is_set())
        time.sleep(.75); p["quick"], p["shown"] = True, now() - 5; s.clicked(True, p["card"]["of"]); t.join(2); check(f"{name}: his click answers it", done == [True], done); check(f"{name}: and practice goes on", until(lambda: state(s)["step"] == "write"), state(s)["step"]); s.room.close()

    # a breath in the middle
    s = opened(); at = now(); s.turn_here("Write", at - .3, at); s.room.close(); s.room.open()
    s.turn_here("Write hello there.", at + .4, at + 1)
    check("an unfinished sentence belongs only to the old lesson", s.room.lesson.draft == "Hello there", s.room.lesson.draft); s.room.close()
    s = opened(); says(s, "Write hello there."); at = now(); s.turn_here("No.", at - .3, at); check("a breath behind his no: it waits, and does not correct him", state(s)["note"] == TEXT["more"] and s.room.lesson.draft == "Hello there", state(s)); s.turn_here("Make that hello Sam.", at + .4, at + 1); check("  and both halves are one sentence", s.room.lesson.draft == "Hello Sam" and state(s)["heard"] == "No, make that hello Sam", state(s)); s.room.close()
    s = opened(); at = now(); s.turn_here("Right.", at - .3, at); s.turn_here("Write", at, at + .1); s.turn_here("hello there.", at + .5, at + 1); check("  also behind the first word", s.room.lesson.draft == "Hello there", state(s)); s.room.close()
    s = opened(live=False); [s.written(x) for x in ("\u201cwrite hello there\u201d", "\u201cno, make that hello Sam\u201d", "\u201csend it\u201d")]; s.clicked(True, s.room.of); [s.written(x) for x in ("\u201ckeep scrolling up\u201d", "\u201cstop\u201d")]; check("typed with the quotation marks, it is the same", state(s)["step"] == "over", state(s)); s.room.close()

    # our own card
    s = opened(); [says(s, x, 0) for x in WAY[:3]]; card = [m["m"] for m in s.pushed if m["t"] == "practice bar" and m["m"]["t"] == "hold"][-1]
    check("the card is made like every other one", card["head"] == "Send to Sam?" and card["yes"] == "Send" and card["body"] == "Hello Sam" and card["of"], card)
    check("and is no real question", s.pending is None); s.clicked(True, "x" * 16); check("another number says nothing", not s.room.lesson.sent); s.clicked(True, card["of"]); check("a click on it sends", s.room.lesson.sent == ["Hello Sam"])
    s.clicked(True, card["of"]); check("once", s.room.lesson.sent == ["Hello Sam"]); check("its number is good for nothing else", s.pending is None and not s.answered); s.room.close()
    s = opened(); [says(s, x, 0) for x in WAY[:3]]; s.turn_here("Yes.", s.room.asked - .2, now()); check("a yes from before the card stood there does not count", not s.room.lesson.sent, vars(s.room.lesson)); s.room.close()
    s = opened(live=False); [s.written(x) for x in ("write hello there", "no, make that hello Sam", "send it", "yes")]; check("a typed yes sends nothing", not s.room.lesson.sent and "Alt + Y" in state(s)["say"], state(s)); s.room.close()

    # stop
    s = opened(); [says(s, x, 0) for x in WAY[:5]]; s.stop(); check("Stop on the bar stops the scrolling", state(s)["step"] == "over" and not s.room.lesson.rolling, state(s)["step"]); s.room.close()
    s = opened(); s.mode = ""; s.begins(); s.rests(); check("a call that has just begun: no model reads the window behind it", s.jobs.empty() and not s.head, s.jobs.queue); s.room.close()
    s = opened(); s.key_held(True); check("the key for dictation writes nowhere", not s.dictation.on and any(m["t"] == "note" for m in s.pushed), s.pushed[-1]); s.room.close()

    # when nothing is heard
    s = opened(); s.heard_from = 0.0; s.room.last = now() - 9; time.sleep(.3); check("somebody who still reads is not told that his microphone is off", not state(s)["deaf"], state(s)); s.room.last = now() - 16; check("  but after a while that nothing was loud enough", until(lambda: state(s)["deaf"]) and state(s)["note"] == TEXT["quiet"], state(s)); s.room.close()
    s = opened(); s.heard_from, s.opened, s.listening = 0.0, time.monotonic() - 9, Fake(health=Fake(nonzero=0.0)); check("a silent microphone is noticed, and typing is one press away", until(lambda: state(s)["deaf"] and state(s)["note"] == TEXT["mute"]), state(s)); s.pushed.clear(); s.room.clicked(dict(t="hand"))
    check("  that press opens the box on the bar", dict(t="practice bar", m=dict(t="write", on=True)) in s.pushed and state(s)["lead"].startswith("Type"), s.pushed); s.room.close()
    s = opened(); s.heard_from = now() - 7; s.room.last = now() - 9; check("sound without words", until(lambda: state(s)["note"] == TEXT["mumble"]), state(s)); says(s, "Write hello there.", 0); check("  is over with the first words", until(lambda: not state(s)["deaf"]) and state(s)["note"] == "", state(s)); s.room.close()
    s = opened(live=False); check("without a call it says where to press", state(s)["step"] == "talk" and "Ctrl + Alt + L" in state(s)["note"], state(s)); s.state = "live"; check("and with one the first sentence is there", until(lambda: state(s)["step"] == "write") and s.mode == "practice", state(s)); s.room.close()
    s = opened(kind="none", live=False); check("without a voice it is about typing from the start", state(s)["step"] == "write" and state(s)["lead"].startswith("Type"), state(s)); s.room.close()

    # the window
    s = opened(); s.room.there(False); check("the window is gone: practice is over", until(lambda: not s.practising, 4) and s.mode == "", s.mode)
    s = opened(); s.room.there(False); time.sleep(.3); s.room.there(True); time.sleep(2.2); check("a page that comes back goes on where it was", s.practising); s.room.close()
    was, rehearsal.Room.COMES = rehearsal.Room.COMES, .3; s = session(); s.host.addons["hello"].practise(); check("a window that never comes gives his words back, and says so", until(lambda: not s.practising, 3) and any(m.get("text") == TEXT["failed"] for m in s.pushed), s.pushed[-2:]); rehearsal.Room.COMES = was
    s = opened(); s.room.lesson.hear = lambda *a, **k: 1 / 0; says(s, "Delete my files."); check("a mistake in the lesson lets nothing through", not reached(s) and s.practising, reached(s)); s.room.close()

    # what comes after it
    s = opened(); [says(s, x, 0) for x in WAY]; check("three things to try for real, from what is here", until(lambda: len(state(s)["three"]) == 3) and "open Notepad" in state(s)["three"], state(s)["three"]); ran = []; s.written = ran.append; s.room.clicked(dict(t="try", n=1))
    check("a click on one does it, and the window makes room", until(lambda: ran) == ["open Notepad"] and "close-practice" in shell(s), (ran, shell(s)))
    s = opened(); [says(s, x, 0) for x in WAY]; s.outcome = (time.time() + .01, "set a timer", "", 0); check("said instead: the window makes room as well, however quick it was", until(lambda: "close-practice" in shell(s)), shell(s))
    s = opened(); s.room.clicked(dict(t="try", n=0)); check("not before the end", s.practising); s.room.clicked(dict(t="esc")); check("Escape closes it", not s.practising and "close-practice" in shell(s))
    s = session(); s.mode, s.quiet_till = "hush", None; s.host.addons["hello"].practise(); s.room.there(True); s.room.close(); check("he had asked for quiet: that is still so", s.mode == "hush", s.mode)
    import access
    s, had = opened(), dict(access.wants); seen = []
    for size, contrast in ((150, "strong"), (200, "usual")):
        access.wants.update(size=size, contrast=contrast); s.room.show(); seen.append([(m["size"], m["contrast"]) for m in s.pushed if m["t"] == "practice"][-1])
    access.wants.update(had); s.room.close(); check("text size and contrast are those of now, each time it is shown", seen == [(150, "strong"), (200, "usual")], seen)
    check("what it tells the windows can be sent", bool(json.dumps(s.pushed)))


lesson(); door()
print(f"{count - len(bad)}/{count}"); sys.stdout.flush(); os._exit(bool(bad))
