"""Short commands that sound alike: "undo that" is written down as "and do that", "unmute" as "on mute". With a stand-in for the speech model that says how well words fit; the weights are ones
that small.en gave for voices of this kind. What the real model hears is measured apart from this, see out/DayVoice.md.

    python lab/twins_test.py        no model, no window, no sound. Seconds
"""
import sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
import app, twins, undo, words

failed = []
def check(name, ok, seen=""):
    print("PASS" if ok else "FAIL", name, "" if ok else seen); failed.extend([name] * (not ok))


def judge(far, own=-3.0):
    """The words that were written weigh own, and any others so much less."""
    first = []
    def weigh(said): first.append(said) if not first else None; return own - (0 if said == asked else far), []
    asked = None
    def ask(text):
        nonlocal asked
        asked = text.split(); return text, Fake(weigh=weigh)
    return ask


near = lambda text, far, state=twins.SURE: twins.mend(*judge(far)(text), lambda verb, what: state)
for wrote, meant in {"And do that.": "Undo that.", "Hey Terp and do that.": "Hey Terp undo that.", "and do the rename": "Undo the rename", "On mute.": "Unmute.", "On mute my mic.": "Unmute my mic.", "I mute my mic and OBS.": "Unmute my mic in OBS.",
                     "Ado the rename.": "Undo the rename.", "And do.": "Undo.", "And do that, go back.": "Undo that, go back.", "A mute Discord for me.": "Unmute Discord for me.", "Oops, and do that now.": "Oops, undo that now.", "That's not right. And do it.": "That's not right. Undo it."}.items():
    told = []; kept = wrote.replace("and OBS", "in OBS"); got = twins.mend(*judge(4)(wrote), lambda *a: twins.SURE, lambda text, new: told.append((text, new)))
    check(f"{wrote!r} stays, and the brain hears of {meant!r}", got == kept and [(a, b.lower()) for a, b in told] == [(kept, meant.lower())], (got, told))
    check(f"{wrote!r} is never turned round, however it sounds", all(near(wrote, 0, state) == kept for state in (None, twins.AMID, twins.SURE)))
for wrote in ("Mute the music and Discord.", "Mute my mic and Spotify.", "Stop the recording and Spotify.", "Unmute the music and Teams."):
    both = wrote.replace(" and ", " in "); heard = {w: near(wrote, far) for w, far in (("and", 4), ("in", -1))}
    check(f"{wrote!r} is two things: none of them is lost", heard["and"] == wrote and twins.mend(wrote) == wrote, heard)
    check("  unless the sound says \"in\"", heard["in"] == both, heard)
for wrote in ("Mute my mic and Discord.", "Stop the recording and OBS.", "Mute the music and Spotify."):
    got = near(wrote, 4), twins.mend(wrote); check(f"{wrote!r} is still \"in\" there", got == (wrote.replace(" and ", " in "),) * 2, got)
for wrote in ("And mute the mic.", "And mute it.", "I mute my mic."):
    got = near(wrote, 11, None); check(f"{wrote!r} that was really said stays", got == wrote, got)
for wrote in ("And do that for me.", "And do that too.", "And do it again.", "I mute the TV during ads.", "And mute the trailer.", "I like it when you do that.", "And pin it to the top.", "And then we do that.", "I'm like, wow.", "Open the settings. And check it."):
    got = near(wrote, 0); check(f"{wrote!r} is no such command, however it sounds", got == wrote, got)
told = []; got = twins.mend(*judge(9)("And do that."), lambda *a: twins.SURE, lambda text, new: told.append(new)); check("in doubt it stays as it was heard, and the brain is told what it may have been", (got, told) == ("And do that.", ["Undo that."]), (got, told))
for text, state, far in (("And do that.", None, 9), ("And do that.", twins.SURE, 17), ("And do it again.", twins.SURE, 9), ("And mute it.", None, 9), ("And mute it.", twins.AMID, 9)):
    told = []; twins.mend(*judge(far)(text), lambda *a: state, lambda text, new: told.append(new)); check(f"no doubt about {text!r} at {far}, {state}", not told, told)
check("nothing was done: there is nothing to undo", near("And do that.", 0, None) == "And do that." and near("And do that.", 0, twins.AMID) == "And do that.")
for wrote in ("And check it.", "And star this mail.", "I like it.", "I follow him.", "On select all.", "And lock it."):
    check(f"{wrote!r} is never turned round, however it sounds", all(near(wrote, 0, state) == wrote for state in (None, twins.AMID, twins.SURE)))
told = []; got = twins.mend(*judge(9)("And do the rename."), lambda *a: twins.SURE, lambda text, new: told.append(new)); check("also with a name behind it", (got, told) == ("And do the rename.", ["Undo the rename."]), (got, told))
told = []; check("no model here to ask: it stays, and the brain is told", twins.mend("And do that.", None, lambda *a: twins.SURE, lambda text, new: told.append(new)) == "And do that." and told == ["Undo that."])
fits = lambda text, **far: twins.mend(text, Fake(weigh=lambda said: (-(next((n for k, n in far.items() if k.replace("_", " ") == " ".join(words.clean(" ".join(said)))), 20)), [])))
for wrote, meant, far in (("Ticket.", "Tick it.", dict(ticket=3, tick_it=8, take_it=12)), ("Cancel the time.", "Cancel the timer.", dict(cancel_the_time=3, cancel_the_timer=6)), ("Market is unread.", "Mark it as unread.", dict(market_is_unread=5, mark_it_as_unread=9, mark_it_as_read=14)),
                          ("Ticket.", "Ticket.", dict(ticket=3, tick_it=8, take_it=8.5)), ("Nude Discord.", "Nude Discord.", dict(nude_discord=3, mute_discord=6, unmute_discord=6.5)), ("Ticket.", "Ticket.", dict(ticket=3, tick_it=11))):
    got = fits(wrote, **far); check(f"{wrote!r} and {far}: {meant!r}", got == meant, got)
for wrote in ("Close the tab.", "Open the window.", "What time is it?", "Tell Sam I like it.", "Scroll down.", "Yes.", "No.", "Stop.", "Never mind.", "Okay.", "Do it.", "Delete it.", "Send it.", "Post it.", "Don't send it."):
    got = near(wrote, 0); check(f"{wrote!r} is left alone", got == wrote, got)

# Nothing that is sent, gone, paid, agreed to or stopped can come of it, whatever was written
RISKY = set("send delete remove erase pay buy post publish order confirm accept allow yes yeah yep okay ok sure install uninstall submit reply share trash discard close quit stop unfriend".split())
check("nor is one of its rivals ever given", not set(twins.KNOWN) & set(twins.RIVALS))
check("what sends or deletes stays as it was heard", all(near(t, 0, state) == t for t in ("And delete it.", "And send the mail.", "Don't delete it.") for state in (None, twins.AMID, twins.SURE)))
check("this and that are as good as it", near("Pin that.", 0) == "Pin that.")
got = fits("And pen this tab.", and_pen_this_tab=3, pin_this_tab=4, unpin_this_tab=20); check("something was said before it, so it is no \"pin\"", got == "And pen this tab.", got)
check("the opposite of what was heard is no better hearing", near("Deselect all.", 0) == "Deselect all." and near("Unmark it.", 0) == "Unmark it.")
every = [k for k in twins.KNOWN] + [twins.undone(f"And {verb} it.")[0] for verb in twins.TURNS]
check("none of the commands it can give is one that sends, deletes, pays or agrees", not [k for k in every if RISKY & set(words.clean(k)) or words.verdict(k) is True or words.is_stop(k)], [k for k in every if RISKY & set(words.clean(k)) or words.verdict(k) is True or words.is_stop(k)])

# In a call: what he dictates or answers stays, the voice service's copy goes the same way, and what happened counts
def call(mode="", pending=None, done=None, recent=()):
    s = app.Session.__new__(app.Session); s.active, s.asked = None, (time.perf_counter(),) * 2; s.mode, s.pending, s.host, s.piece, s.recent, s.logged = mode, pending, Fake(addons={}), ("", 0.0), list(recent), []
    s.terppilot = Fake(past=Fake(done=[Fake(at=time.time() - done)] if done is not None else [])); s.log = lambda kind, **k: s.logged.append((kind, k)); return s
text, model = judge(4)("And do that.")
check("in a call", call(done=5).twin(text, model) == text)
check("while he dictates it stays", call(mode="dictate", done=5).twin(text, model) == text)
check("and as the answer to a question", call(pending=dict(what="Send it"), done=5).twin(text, model) == text)
s = call(done=5); s.heard_twice("And do that"); check("the voice service's copy brings the doubt too", s.doubted[:2] == ("And do that", "Undo that"), s.doubted)
doubt, far = judge(9)("And do that.")
def lines(s, goal): s.service_rules = s.last_reply = s.job = None; return [x for x in s.planner_talk([("user", "Rename it."), ("user", goal)], goal) if x.startswith("note: ")]
s = call(done=5); kept = s.twin(doubt, far); check("in doubt: his words as they were heard, with a note", kept == doubt and len(lines(s, "Hey Terp and do that.")) == 1 and 'undo nothing yet, and only ask exactly "Undo that?"' in lines(s, doubt)[0], lines(s, doubt))
check("not for the next request, nor later", not lines(s, "Open the door.") and not (setattr(s, "doubted", (*s.doubted[:2], time.perf_counter() - 60)) or lines(s, doubt)))
for told in ("The album is open. Next I can sort it by date.", "The speakers are muted. Do you want me to mute the notifications as well?"):
    s = call(done=5, recent=[("user", "Mute it."), ("assistant", told)]); got = s.twin(text, model), s.twin(*judge(0)("And mute it.")), lines(s, text)
    check("he may be answering an offer", got == (text, "And mute it.", []), got)
s = call(done=900); s.twin(doubt, far); check("nothing was done: no note", not lines(s, doubt))
with patch.object(app.pc, "volume", lambda: (40, False)):
    s = call(recent=[("user", "Mute my mic."), ("assistant", "Done.")]); s.twin(*judge(9)("And mute my mic.")); check("he had it muted before", len(lines(s, "And mute my mic.")) == 1)
    check("and the brain asks before it opens the microphone", 'unmute nothing yet, and only ask exactly "Unmute my mic?"' in lines(s, "And mute my mic.")[0], lines(s, "And mute my mic."))
    s = call(); s.terppilot.past = undo.Past(); mic = [True]; undo.setting(s, "other", "your microphone in OBS", (False,), lambda: (mic[0],), None, now=(True,))
    check("muted before the call began", s.speaks_for("mute", "my mic in obs") == twins.SURE)
    undo.setting(s, "other", "your microphone in OBS", (True,), lambda: (mic[0],), None, now=(False,)); check("and unmuted since", s.speaks_for("mute", "my mic in obs") is None)
    s = call(recent=[("user", "Mute my mic.")]); s.service_rules = s.last_reply = s.job = None; early = s.planner_talk([], "Hate her."); s.twin(*judge(9)("I mute my mic."))
    check("words that come after the brain has begun bring their doubt along", "Unmute my mic?" in early.doubt("Hate her. I mute my mic.") and early.doubt("Open the door.") == "", early.doubt("Hate her. I mute my mic."))
    s = call(recent=[("user", "Mute my mic in OBS.")]); kept = s.twin("I mute my mic and OBS.", Fake(weigh=lambda said: ({"and": -9, "in": -3}.get(said[-2], 0) - 9 * (said[0] == "Unmute"), None))); check("nor does a mended \"in OBS\" lose it", kept == "I mute my mic in OBS." and len(lines(s, kept)) == 1, (kept, s.doubted))
    for begun, there in (("Hate her.", twins.SURE), ("Open the mixer", twins.AMID)):
        s = call(recent=[("user", "Mute my mic in OBS.")]); s.piece = (begun, 1.0); got = s.speaks_for("mute", "my mic in obs"); check(f"{begun!r} before it", got == there, got)
    s = call(recent=[("user", "Unmute my mic.")]); check("he had it unmuted before", s.twin(*judge(0)("And mute my mic.")) == "And mute my mic." and not lines(s, "And mute my mic."))
print("FAILED: " + ", ".join(failed) if failed else "twins: all good"); sys.stdout.flush()
import os; os._exit(bool(failed))
