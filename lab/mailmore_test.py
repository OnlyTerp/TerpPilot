"""The four things that are added to his mail (mailmore.py): each has a switch of its own, does nothing while that is off or his words leave a doubt, and puts nobody in a mail whom he did not name.
On the stand-in for classic Outlook of mailapp_test.py, with invented people. No window, no model.

    python lab/mailmore_test.py
"""
import datetime as dt, sys
from types import SimpleNamespace as Fake
from mailapp_test import ANNA, LENA, NOW, OTHER, ROBIN, Item, Many, receipts, says
import mailapp, mailmore, mailstore, mailweb, parts
good = bad = 0
ALL = mailmore.SWITCHES


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


def switch(*on):
    parts.NOW = parts.read(said=dict(mail={k: k in on for k in ALL}))


class World:
    """Classic Outlook with three mails, the first one open."""
    def __init__(s):
        s.sent, s.moved, s.kept, s.shown, s.open, s.archive, s.chosen, s.told, s.asked, s.yes = [], [], [], [], None, Fake(Name="Archive"), Many(), [], [], True
        s.inbox = Many([Item(s, ANNA, "Can we meet on Thursday?", "Would Thursday at 11 work? Please tell me before five.", [ROBIN], True, 3, cc=[OTHER]), Item(s, OTHER, "Your contract", "One signature is missing. Please sign it.", [ROBIN], True, 30), Item(s, LENA, "Invoice 2026-118", "Attached.", [ROBIN], True, 40)])
        s.mine = Many([Item(s, ROBIN, "Key", "Can you send me a second key?", [LENA], True, 50)]); at = NOW + dt.timedelta(1)
        meet = Fake(Subject="Kick-off", Start=at, End=at + dt.timedelta(hours=1), AllDayEvent=False, Organizer="Anna Berger", Location="Room 2", Respond=lambda how, quiet: Fake(Send=lambda: s.told.append(how)))
        s.invite = Item(s, ANNA, "Invitation: Kick-off", "Please join.", [ROBIN], True, 1); s.invite.Class = 53; s.invite.GetAssociatedAppointment = lambda add: meet
        space = Fake(GetDefaultFolder=lambda n: Fake(Items={6: s.inbox, 5: s.mine, 9: Many()}[n]), GetItemFromID=lambda i: next(x for x in [*s.inbox, *s.mine] if x.EntryID == i))
        app = Fake(GetNamespace=lambda n: space, ActiveWindow=lambda: None, ActiveExplorer=lambda: Fake(Selection=s.chosen, ActiveInlineResponse=None), ActiveInspector=lambda: Fake(CurrentItem=s.open) if s.open else None, CreateItem=lambda n: Item(s))
        s.window = Fake(app="OUTLOOK.EXE", at=dict(window_id=1)); s.job = Fake(check=lambda: None, waited=0, report="", window=s.window, goal="", spoken="")
        s.web = mailweb.Mailweb(Fake(data=receipts(s), terppilot=s.job, approve=s.approve, system=None, desktop=Fake(shy=lambda hwnd: False, windows=lambda: [dict(app_name="outlook.exe", window_id=1)]), addons={}, asked=""))
        s.web.app.outlook.app, s.web.app.bird.there = (lambda: app), (lambda: False); s.chosen.append(s.inbox[0])
    def approve(s, what, item="", many=()): s.asked.append(f"{what} | {item}"); return s.yes
    def say(s, goal, **step): s.job.goal = s.job.spoken = goal; return says(s.web.serve, dict(step, do="mail"), s.window)
    def hints(s, goal): s.job.goal = s.job.spoken = goal; return s.web.fits(goal)
    def who(s): return [(r.Address, r.Type) for r in s.open.Recipients] if s.open else []


LINES = ["reply that Thursday works and cc Lena Hofmann", "who is still waiting for an answer from me", "accept it", "forward this to Lena Hofmann", "reply that Thursday works", "what needs me today", "write Lena that the key is here", "archive this", "find the invoice from Lena", "tell her yes, and ask who answered", "is anybody waiting for me", "make it shorter", "say yes to the invitation"]


def off():
    """The way it was: with no switch, and for all that is none of the four with every switch."""
    had = mailmore.More.hint, mailmore.More.quick, mailmore.More.take
    w = World(); w.inbox.append(w.invite); w.chosen[:] = [w.invite]
    def see(line): return w.hints(line), w.web.quick(line, w.window)
    mailmore.More.hint, mailmore.More.quick, mailmore.More.take = lambda s, g: "", lambda s, t, x: None, lambda s, a, b: None
    before = {x: see(x) for x in LINES}; mailmore.More.hint, mailmore.More.quick, mailmore.More.take = had
    switch(); check("all off: what the planner reads, and what needs none, is as before", {x: see(x) for x in LINES} == before)
    parts.NOW = parts.read(said={}); check("when nothing is written in the file: copies, and none of the others", [x for x in ALL if mailmore.More.on(x)] == ["copies"]); switch()
    switch(*ALL); w.chosen[:] = [w.inbox[0]]
    for line in ("reply that Thursday works", "what needs me today", "write Lena that the key is here", "archive this", "find the invoice from Lena", "make it shorter", "send it", "tell Anna Berger Thursday at 11 is fine", "reply all, I'm in", "forward this to Lena Hofmann", "write Anna that she can copy the text"):
        w.job.goal = w.job.spoken = line; check(f"all on, and none of the four: nothing is added: {line}", w.web.more.hint(line) == "" and w.web.more.quick(line, w.window) is None and w.web.more.take(dict(do="mail", act="reply", text="x"), w.window) is None, w.web.more.hint(line)[:300])
    for one, line, act in (("copies", LINES[0], "reply"), ("waits", LINES[1], "waiting"), ("invites", LINES[2], "invite")):
        w.chosen[:] = [w.invite if one == "invites" else w.inbox[0]]
        switch(*[x for x in ALL if x != one]); w.job.goal = w.job.spoken = line; without = w.web.more.hint(line), w.web.more.quick(line, w.window), w.web.more.take(dict(do="mail", act=act, text="Yes", answer="accept"), w.window)
        switch(one); check(f"{one} alone: only its own switch turns it on", without == ("", None, None) and w.web.more.hint(line) != "", without)
    try: parts.read(said=dict(mail=dict(copies="yes"))); wrong = False
    except parts.Wrong: wrong = True
    check("a switch is true or false", wrong)


def copies():
    switch("copies"); w = World(); goal = "reply that Thursday works and cc Lena Hofmann"
    check("the planner hears that it can be done", '"cc":["Lena Hofmann"]' in w.hints(goal))
    got = w.say(goal, act="reply", text="Thursday works."); check("the copy goes in though the planner left it off, and nothing is sent", w.who() == [(ANNA[1], 1), (LENA[1], 2)] and not w.sent and "not sent" in got and "Lena Hofmann" in got, (got, w.who()))
    w = World(); got = w.say(goal, act="reply", text="Thursday works.", cc=["Lena Hofmann"], send=True); check("sent once, after one yes that names both with their addresses", len(w.sent) == 1 and w.sent[0][0] == [ANNA[1], LENA[1]] and len(w.asked) == 1 and ANNA[1] in w.asked[0] and LENA[1] in w.asked[0] and "Lena Hofmann" in got, (got, w.sent, w.asked))
    w = World(); w.yes = False; w.say(goal, act="reply", text="Thursday works.", send=True); check("a no: nothing is sent", not w.sent and len(w.asked) == 1, w.sent)
    w = World(); w.say("reply that Thursday works", act="reply", text="Thursday works."); got = w.say("send it", act="send"); check("a plain answer is as before: to her alone", w.sent[0][0] == [ANNA[1]], w.sent)
    w = World(); w.say("reply that Thursday works", act="reply", text="Thursday works."); got = w.say("add Lena Hofmann in copy, then send it", act="copy", cc=["Lena Hofmann"], send=True); check("into a draft that is open, and sent", len(w.sent) == 1 and w.sent[0][0] == [ANNA[1], LENA[1]], (got, w.sent))
    w = World(); w.say("reply that Thursday works", act="reply", text="Thursday works."); got = w.say("cc Lena Hofmann and send it", act="send"); check("the planner only says send: the copy is in it all the same", len(w.sent) == 1 and w.sent[0][0] == [ANNA[1], LENA[1]], (got, w.sent))
    for line in ("Add Lena Hofmann so she knows the time changed.", "Put Lena Hofmann on it, she knows bikes", "Oh, and add Lena Hofmann too"):
        w = World(); w.say("reply that it works", act="reply", text="It works."); got = w.say(line, act="copy", cc=["Lena Hofmann"]); check(f"with a draft open, somebody more in it: {line}", w.who() == [(ANNA[1], 1), (LENA[1], 2)] and not w.sent, (got, w.who()))
        w = World(); w.job.goal = line; check("and without a draft nothing is taken from it", w.web.more.named(line) is None, w.web.more.named(line))
    w = World(); w.say("reply that it works", act="reply", text="It works.")
    for line in ("Add Friday as the date", "add that I'm away", "Put Thanks at the end", "Add Harbor Street 5 as the address", "Include Friday and Monday"): w.job.goal = line; check(f"no person: {line}", w.web.more.named(line) is None or line.startswith("Put Thanks"), w.web.more.named(line))
    w = World(); got = w.say("cc Lena Hofmann too", act="copy", cc=["Lena Hofmann"]); check("no draft: nothing is done, and it says what to do", "no draft is open" in got and w.open is None, got)
    w = World(); got = w.say("reply that it works and cc Anna", act="reply", text="It works.", send=True); check("two of that name: he is asked, and nothing is written", "Anna Berger" in got and "Anna Bergmann" in got and w.open is None and not w.sent, got)
    w = World(); got = w.say("reply that it works and cc Zoe Quist", act="reply", text="It works.", send=True); check("somebody unknown: he is asked, and nothing is written", "no Zoe Quist" in got and w.open is None and not w.sent, got)
    w = World(); got = w.say("reply all that it works and cc Anna Bergmann", act="reply", text="It works.", all=True, send=True); check("she is in it already: once", w.sent and w.sent[0][0] == [ANNA[1], OTHER[1]], (got, w.sent))
    w = World(); got = w.say("answer everybody except Anna Bergmann that it works, and cc Lena Hofmann", act="reply", text="It works.", send=True); check("one out and one in, though the planner forgets both: the card and the mail have the same two", w.sent and w.sent[0][0] == [ANNA[1], LENA[1]] and OTHER[1] not in w.asked[0], (got, w.sent, w.asked))
    w = World(); got = w.say("reply to her and Anna Bergmann both that it works", act="reply", text="It works.", send=True); check("both that he names get it, though the step answers one", w.sent and w.sent[0][0] == [ANNA[1], OTHER[1]] and OTHER[1] in w.asked[0], (got, w.sent))
    w = World(); got = w.say("reply to Anna Berger and Lena Hofmann that it works", act="reply", text="It works.", send=True); check("and by name", w.sent and w.sent[0][0] == [ANNA[1], LENA[1]], (got, w.sent))
    for line in ("reply to Tom and tell him yes", "reply to her and attach the file", "answer him and archive it", "reply to Anna and forward it to Tom", "write him and Thursday works", "reply to Lena and say thanks"): check(f"nobody more: {line}", World().web.more.named(line) is None, World().web.more.named(line))
    w = World(); got = w.say("reply to everybody but Bergmann gladly", act="reply", text="I'm in.", send=True); check("a word too many behind her name does not leave her in it", w.sent and w.sent[0][0] == [ANNA[1]], (got, w.sent))
    w = World(); got = w.say("tell them all I'm in, except Anna Bergmann", act="reply", text="I'm in.", send=True); check("the one he does not want is named at the end", w.sent and w.sent[0][0] == [ANNA[1]], (got, w.sent))
    for line in ("tell them all it works except Thursday", "reply that all is fine", "tell everyone lunch is on me", "keep it short and leave out the price"): w = World(); w.job.goal = line; check(f"nobody is named: {line}", not [x for x in (w.web.more.named(line) or ([], []))[1] if x != "Thursday"] and not (w.web.more.named(line) or ([], []))[0], w.web.more.named(line))
    for line, want in {"add Friday to the mail": None, "add Sofia to that, she should know": (["Sofia"], []), "reply to Tom with Priya and Omar in copy": (["Priya", "Omar"], []), "go to lunch with Tom and copy the address": None, "write Tom with a copy of the plan": None, "everyone but Priya gets this": ([], ["Priya"]), "copy Anna Berger, she's handling the layout": (["Anna Berger"], []), "copy Tom and Priya, they asked": (["Tom", "Priya"], []), "copy Berlin into the subject": None}.items(): got = World().web.more.named(line); check(f"who is meant: {line}", got == want, got)
    w = World(); w.say("reply that it works and cc Lena Hofmann", act="reply", text="It works."); got = w.say("actually take Lena off again", act="copy", without=["Lena"]); check("taken out of the draft that is open", w.who() == [(ANNA[1], 1)] and not w.sent and "not sent" in got, (got, w.who()))
    got = w.say("take Lena off", act="copy", without=["Lena"]); check("she is not in it: it says who is", "not in the draft" in got and ANNA[1] in got, got)
    w = World(); w.say("reply all", act="reply", text="It works.", all=True); got = w.say("leave Anna out and send it", act="copy", without=["Anna"], send=True); check("two in it have that name: he is asked, and nothing goes out", not w.sent and "Ask him which" in got, (got, w.sent))
    w = World(); w.say("reply that it works", act="reply", text="It works."); got = w.say("take Anna Berger off and send it", act="copy", without=["Anna Berger"], send=True); check("nobody would be left: nothing goes out", not w.sent and "nobody is left" in got, (got, w.sent))
    real = mailmore.More.put; mailmore.More.put = lambda s, program, window, p, who: [real(s, program, window, x, who) for x in (p, mailstore.Person(*OTHER))]
    w = World(); got = w.say(goal, act="reply", text="Thursday works.", send=True); mailmore.More.put = real; check("one too many in it: it is not sent and not asked about", not w.sent and not w.asked and "exactly those" in got, (got, w.sent))


def invites():
    switch("invites"); w = World(); w.inbox.append(w.invite); w.chosen[:] = [w.invite]
    hint = w.hints("accept it"); check("the planner hears when it is", "from noon to 1 PM" in hint and '"act":"invite"' in hint, hint[-500:])
    check("accept it, with an invitation open, needs no planner", w.web.quick("accept it", w.window) == dict(do="mail", act="invite", answer="accept"), w.web.quick("accept it", w.window))
    w.yes = False; w.say("accept it", act="invite", answer="accept"); check("a no: nobody is told", w.told == [] and len(w.asked) == 1)
    w.yes = True; got = w.say("accept it", act="invite", answer="accept"); check("a yes that names who hears of it and when", w.told == [3] and f"Anna Berger ({ANNA[1]})" in w.asked[-1] and "Kick-off" in w.asked[-1] and "from noon to 1 PM" in w.asked[-1] and "is told" in got, (got, w.asked, w.told))
    got = w.say("suggest Wednesday instead", act="invite", answer="propose", when="Wednesday"); check("another time is a reply, as before", w.told == [3] and "act reply" in got, got)
    w.web.more.clash = lambda *a: ["Dentist"]; got = w.say("accept it unless there's a clash", act="invite", answer="accept"); check("unless there is a clash, and there is one: it is not accepted", w.told == [3] and "Dentist" in got, got)
    w.chosen[:] = [w.inbox[0]]; check("an ordinary mail: accept it is for the planner", w.web.quick("accept it", w.window) is None); got = w.say("accept it", act="invite", answer="accept"); check("and is no invitation", "no invitation" in got and w.told == [3], got)


def waits():
    switch("waits"); w = World(); check("asked in his words, it needs no planner", w.web.quick("who is still waiting for an answer from me", w.window) == dict(do="mail", act="waiting"))
    got = w.say("who is still waiting for an answer from me", act="waiting"); check("who waits for him: all by name, and not the one who owes him", "Anna Berger" in got and "Anna Bergmann" in got and "Lena" not in got and "for an answer from you" in got, got)
    got = w.say("who hasn't answered me yet", act="silent"); check("whose answer he waits for: the other way round", "Lena Hofmann" in got and "Anna" not in got, got)
    tail = lambda line: w.hints(line).partition("Counted from his mail")[2]
    for line in ("Who's been sitting there without an answer from me the longest?", "what's waiting on me today, just the important stuff", "who have I not answered yet", "which people haven't heard back from me", "who hasn't got an answer from me", "who do I still owe a reply"):
        got = tail(line); check(f"he owes: {line}", "he owes it" in got and "Anna Bergmann, since" in got and "Lena" not in got, got)
    for line in ("Who hasn't replied to me about anything this week?", "who still owes me an answer", "whose answer am I waiting for", "did anyone never get back to me, who was it"):
        got = tail(line); check(f"they owe: {line}", "they owe him" in got and "Lena Hofmann" in got and "Anna" not in got, got)


if __name__ == "__main__":
    mailapp.undo.note = mailweb.undo.note = lambda *a, **k: None
    for part in (off, copies, invites, waits): print("==", part.__name__); part()
    print(f"mailmore: {good} good" + f", {bad} bad" * bool(bad)); sys.exit(bool(bad))
