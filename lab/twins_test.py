"""Short commands that sound alike: "undo that" is written down as "and do that", "unmute" as "on mute". With a stand-in for the speech model that says how well words fit; the weights are ones
that small.en gave for voices of this kind. What the real model hears is measured apart from this, see out/DayVoice.md.

    python lab/twins_test.py        no model, no window, no sound. Seconds
"""
import sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
import app, twins, words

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
    got = near(wrote, 4); check(f"{wrote!r}, and the sound fits the other as well: {meant!r}", got.lower() == meant.lower(), got)
for wrote in ("And mute the mic.", "And mute it.", "I mute my mic."):
    got = near(wrote, 11, None); check(f"{wrote!r} that was really said stays", got == wrote, got)
for wrote in ("And do that for me.", "And do that too.", "And do it again.", "I mute the TV during ads.", "I do the dishes now.", "I like it when you do that.", "And pin it to the top.", "And then we do that.", "I'm like, wow.", "Open the settings. And check it."):
    got = near(wrote, 0); check(f"{wrote!r} is no such command, however it sounds", got == wrote, got)
check("something was just done, so a little less will do", near("And do that.", 14) == "Undo that.")
check("nothing was done: there is nothing to undo", near("And do that.", 0, None) == "And do that." and near("And do that.", 0, twins.AMID) == "And do that.")
for wrote in ("And check it.", "And star this mail.", "I like it.", "I follow him.", "On select all.", "And lock it."):
    check(f"{wrote!r} is never turned round, however it sounds", all(near(wrote, 0, state) == wrote for state in (None, twins.AMID, twins.SURE)))
check("in the middle of a sentence it has to be plainer", near("And mute it.", 5.2, None) == "Unmute it." and near("And mute it.", 5.2, twins.AMID) == "And mute it.")
check("no model here to ask: what has just happened decides", twins.mend("And do that.", None, lambda *a: twins.SURE) == "Undo that." and twins.mend("And do that.", None, lambda *a: None) == "And do that.")
fits = lambda text, **far: twins.mend(text, Fake(weigh=lambda said: (-(next((n for k, n in far.items() if k.replace("_", " ") == " ".join(words.clean(" ".join(said)))), 20)), [])))
for wrote, meant, far in (("Ticket.", "Tick it.", dict(ticket=3, tick_it=8, take_it=12)), ("Cancel the time.", "Cancel the timer.", dict(cancel_the_time=3, cancel_the_timer=6)), ("Market is unread.", "Mark it as unread.", dict(market_is_unread=5, mark_it_as_unread=9, mark_it_as_read=14)),
                          ("Ticket.", "Ticket.", dict(ticket=3, tick_it=8, take_it=8.5)), ("Nude Discord.", "Nude Discord.", dict(nude_discord=3, mute_discord=6, unmute_discord=6.5)), ("Ticket.", "Ticket.", dict(ticket=3, tick_it=11))):
    got = fits(wrote, **far); check(f"{wrote!r} and {far}: {meant!r}", got == meant, got)
for wrote in ("Close the tab.", "Open the window.", "What time is it?", "Tell Sam I like it.", "Scroll down.", "Yes.", "No.", "Stop.", "Never mind.", "Okay.", "Do it.", "Delete it.", "Send it.", "Post it.", "Don't send it."):
    got = near(wrote, 0); check(f"{wrote!r} is left alone", got == wrote, got)

# Nothing that is sent, gone, paid, agreed to or stopped can come of it, whatever was written
RISKY = set("send delete remove erase pay buy post publish order confirm accept allow yes yeah yep okay ok sure install uninstall submit reply share trash discard close quit stop unfriend".split())
check("nor is one of its rivals ever given", not set(twins.KNOWN) & set(twins.RIVALS))
check("a lost don't comes back, and is never taken away", near("And delete it.", 4) == "Don't delete it." and near("And send the mail.", 4, twins.AMID) == "Don't send the mail." and near("And delete it.", 9) == "And delete it." and near("Don't delete it.", 0) == "Don't delete it.")
check("without a model to ask the words stay", twins.mend("And delete it.", None, lambda *a: twins.SURE) == "And delete it.")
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
check("in a call", call(done=5).twin(text, model) == "Undo that.")
check("while he dictates it stays", call(mode="dictate", done=5).twin(text, model) == text)
check("and as the answer to a question", call(pending=dict(what="Send it"), done=5).twin(text, model) == text)
s = call(done=5); check("without a model: something was done five seconds ago", s.twin(text) == "Undo that."); check("the voice service's copy of it too", s.heard_twice("And do that") == "Undo that.")
check("and that is what he is told", s.took_for("Undo that.") and not s.took_for("open the door"))
check("nothing was done, and no model to ask", call().twin(text) == text and call(done=900).twin(text) == text)
with patch.object(app.pc, "volume", lambda: (40, False)):
    check("he had it muted before", call(recent=[("user", "Mute my mic."), ("assistant", "Done.")]).twin("I mute my mic.") == "Unmute my mic.")
    check("he had it unmuted before", call(recent=[("user", "Unmute my mic.")]).twin("And mute my mic.") == "And mute my mic.")
print("FAILED: " + ", ".join(failed) if failed else "twins: all good"); sys.stdout.flush()
import os; os._exit(bool(failed))
