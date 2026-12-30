"""Its own voice coming back through the microphone, him talking over it, and two listeners who wrote down the same words differently. Only the rules: no sound, no model, no window.

    python lab/echo_test.py
"""
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import tongue, words
good, bad = 0, 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:300]}", flush=True)


def left(heard, saying, want, loud=True):
    got = words.not_own(heard, saying, loud); check(f"{heard!r} over {saying[:40]!r}{'' if loud else ', soft'}: {want!r}", got == want, got)


ORDER = "The biggest order is from Priya Nair, who wants forty standing mats."
TIMER = "Your timer is set for twenty five minutes. I will tell you when it is over."
NOTES = "I opened the calculator and the notes. The second one is still loading, so give it a moment."

# ---- a stop counts wherever it stands: before its words, between them, behind them, and when it has just said "stop" itself --------------------------
for loud in (True, False):
    left("Stop. The biggest order is from Priya Nair.", ORDER, "stop", loud); left("The biggest order is stop Priya Nair, who wants", ORDER, "stop", loud); left("The biggest order is from Priya Nair. Stop.", ORDER, "Stop.", loud)
    left("Never mind. Your timer is set for twenty five", TIMER, "never mind", loud); left("Cancel that. Your timer is set for twenty five", TIMER, "cancel that", loud)
for t, says in (("Stop.", "I can stop the timer for you."), ("Never mind.", "Say never mind if it is wrong."), ("No.", "There is no order from last week."), ("Wait.", "You have to wait for the update.")): left(t, says, t)
left("Stop song is a Bach suite.", "The top song is a Bach suite.", "", False)              # "the top" with a mistake in it
left("Stop the timer for you.", "I can stop the timer for you.", "", False)
left("A moment.", NOTES, "")                       # a piece of its own words, however loud

# ---- what he wants, in the words that it is just using ----------------------------------------------------------------------------------------------
for t, says in (("Delete the second one.", NOTES), ("Stop the timer for twenty five minutes.", TIMER), ("Cancel the biggest order.", ORDER), ("Close that tab.", "That tab is already open.")): left(t, says, t)
left("I opened the calculator and the notes. Close the calculator.", NOTES, "Close the calculator."); left("Delete the second one.", NOTES, "", False)
for t, says in (("Run should I open.", "Which one should I open?"), ("Refresh in Paris this afternoon.", "It will rain in Paris this afternoon."), ("Open the second one.", "I opened the second one.")): left(t, says, "")      # no order of his, only badly heard

# ---- no piece of its own words is ever a yes --------------------------------------------------------------------------------------------------------
for says in (ORDER + " Do you want me to delete it? Should I do it?", "Yes, that is done. Should I send it to Bob now, or go ahead and delete it?", "Sure. I can do it now. Okay to send it?"):
    w = says.split(); some = [" ".join(w[i:j]) for i in range(len(w)) for j in range(i + 1, len(w) + 1)]
    seen = [(t, loud) for t in some for loud in (True, False) if words.not_own(t, says, loud) and words.verdict(t)]; check(f"no yes in {says[:40]!r}", not seen, seen)

# ---- two listeners: one word is another, and it is the one that matters -----------------------------------------------------------------------------
for pair in ("turn the lights off|turn the lights on", "scroll down|scroll up", "zoom out|zoom in", "mute the tab|unmute the tab", "unlock the door|lock the door", "install the update|uninstall the update", "move it to Tuesday|move it to Thursday", "open the fourth one|open the fourteenth one",
             "play the 4th one|play the 14th one", "copy the left one|copy the right one", "tell him we could do it|tell him we couldn't do it", "write that I can come|write that I can't come", "set a timer for 15 minutes|set a timer for 50 minutes", "move the file to Work|move the file from Work", "send it to Mara|send it from Mara", "fade in the clip|fade out the clip"):
    a, b = pair.split("|"); check(f"not the same: {pair}", not words.same_request(a, b) and not words.same_request(b, a))
for pair in ("play lofi|Play lo-fi.", "click 14|Click fourteen.", "turn on the lamp|turn the lamp on", "read it in English|Read it in English, please.", "put it into the basket|put it in the basket", "search for Kubek|search for Kubeck", "back up the folder|back the folder up"):
    a, b = pair.split("|"); check(f"the same: {pair}", words.same_request(a, b))
# Only written differently: taken for two requests, the one that is done already would run again
for pair in ("log in to the site|log into the site", "put it in to the basket|put it into the basket", "reopen the tab|re-open the tab", "mark it as unread|mark it as un-read", "it wont open|it won't open", "don't send it|do not send it"):
    a, b = pair.split("|"); check(f"only written differently: {pair}", words.same_request(a, b) and words.same_request(b, a) and not words.heard_better(a, b))
check("moved into or to a folder", words.same_request("move it into the folder", "move it to the folder"))
check("cannot is can't, and neither is can", words.truer("Write that I can't come.", "Write that I cannot come.") and words.truer("Write that I cannot come.", "Write that I can not come.") and not words.truer("Write that I can come.", "Write that I cannot come."))
check("the second listener heard on, not off", words.heard_better("turn the lights off", "turn the lights on") and not words.heard_better("turn on the lamp", "turn the lamp on"))

# ---- the better listener never talks over a no ------------------------------------------------------------------------------------------------------
for a, b, want in (("Open it.", "Nope.", False), ("Delete it.", "Leave it.", False), ("Open Marlo.", "Forget Marlo.", False), ("Bequia.", "Be quiet.", False), ("Tell Dan I can come.", "Tell Dan I can't come.", False), ("Click Marlo.", "Click Mallow.", True), ("Go to Kubek.", "Go back.", True)):
    check(f"whose words: {a} / {b}", words.truer(a, b) == want)
if "de" in tongue.ALL: tongue.use("de"); check("whose words, in German", not words.truer("Senden.", "Nicht senden.") and words.truer("Öffne Kubek.", "Öffne Kuba.")); tongue.use("en")

# ---- the second listener is still writing -----------------------------------------------------------------------------------------------------------
for a, b, want in (("make it 42", "make it forty", False), ("make it 42", "make it forty two", True), ("make it 40", "make it forty", True), ("what is 40 sounds 12", "what is 47 times", False), ("what is 40 sounds 12", "what is 47 times 12", True), ("order 2 desks and 5 lamps", "order two decks and", False),
                   ("order 2 desks and 5 lamps", "order two decks and five lamps", True), ("order 3 lamps", "stop order three", False), ("order 3 lamps", "stop order three lamps", True), ("send it to Dan", "send it to Anna", True), ("remind me at 7", "remind me at seven pm", True)):
    check(f"{'all' if want else 'not all'} of {a!r}: {b!r}", words.caught_up(words.clean(a), words.clean(b))[1] == want)

# ---- it begins to talk while he gives an order --------------------------------------------------------------------------------------------------------
import threading, time                   # noqa: E402  the real session, only for this
from turns_test import Fake, session, SAYS      # noqa: E402


def softened(text, peak=.08, pending=False):
    """The echo canceller took most of his voice away, because TerpPilot began to talk just then. The first sound was still as loud as he is (.08)."""
    s, now = session(), time.perf_counter(); s.push, s.log, s.near, s.speaking, s.saying = lambda **k: None, lambda *a, **k: None, .08, True, SAYS
    s.voice = Fake(hush=lambda: False, say=lambda t: None, know=lambda t: None, go_on=lambda: None); s.pending = dict(at=now - 9, put=now - 9, shown=0, yes=None, done=threading.Event()) if pending else None
    s.ears = Fake(level=.02, peak=peak, talking=False); return bool(s.takes_turn(text, now - .4, now)), s.pending and s.pending["yes"]


for t in ("Open Chrome.", "Go to Twitter.", "Play that.", "Scroll down."): check(f"his order as it begins to talk: {t}", softened(t)[0])
for t, peak in (("Open Chrome.", .02), ("The biggest order is from free and there.", .08), ("The mayor said the work would begin in spring.", .08), ("Should I do it?", .08), ("Do it.", .08), ("Mm-hmm.", .08)): check(f"none of his, peak {peak}: {t}", not softened(t, peak)[0])
for t in ("Yes, do it.", "Open Chrome."): check(f"never a yes: {t}", softened(t, pending=True)[1] is None)

# ---- "See, this is ..." is heard as "See you." -------------------------------------------------------------------------------------------------------
def leaves(text, goes_on, after=.3, voiced=20):
    """Does it hang up? goes_on: he talks on, that many seconds behind these words."""
    s, now, out = session(), time.perf_counter(), []; s.push, s.log, s.near, s.speaking, s.saying, s.call = lambda **k: None, lambda *a, **k: None, .08, False, "", 1
    s.voice = Fake(hush=lambda: False, say=lambda t: None, know=lambda t: None, go_on=lambda: None); s.leave = lambda *a, **k: out.append(1); s.ears = Fake(level=.08, peak=.08, talking=False, since=now - .5, spoke=20)
    s.takes_turn(text, now - .5, now)
    if goes_on: time.sleep(.1); s.ears.since, s.ears.spoke, s.ears.talking = now + after, voiced, True
    end = time.time() + 2.5
    while not out and time.time() < end: time.sleep(.02)
    return bool(out)


for t in ("See you.", "See ya."): check(f"he goes on: no goodbye: {t}", not leaves(t, True))
for t in ("See you.", "Goodbye.", "See you later."): check(f"a goodbye: {t}", leaves(t, False))
check("a goodbye stays one, whoever talks on", leaves("Goodbye.", True) and leaves("See you later.", True) and leaves("Hang up.", True))
check("a click behind it is no going on, nor somebody much later", leaves("See you.", True, voiced=3) and leaves("See you.", True, after=1.4))

print("all good" if not bad else f"{bad} failed"); sys.exit(bool(bad))
