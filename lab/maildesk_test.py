"""Who gets a mail and who does not, who waits for him, how he writes and what an invitation says: by rules, on invented mails. No window and no model.

    python lab/maildesk_test.py
"""
from here import LAB, ROOT
import datetime as dt, sys
from email import message_from_string, policy
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import maildesk, mailstore
from mailstore import Mail
from pc import Trouble
good = bad = 0
NOW = dt.datetime(2026, 12, 30, 10, 0)          # a Wednesday


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


def tried(step, said):
    try: return maildesk.fair(step, said)
    except Trouble as e: return f"NO: {e}"


def who():
    for said, want in {"reply that Thursday works and cc Tom": ["Tom"], "loop in Tom on this": ["Tom"], "Loop Tom Reed in": ["Tom Reed"], "answer her and copy in Priya and Omar": ["Priya", "Omar"], "reply yes with Tom in copy": ["Tom"], "Put Priya on cc.": ["Priya"], "keep Tom in the loop": ["Tom"],
                       "tell her it's fine, and add Tom to the thread": ["Tom"], "bring Priya into this": ["Priya"], "reply all and bcc Sofia Marsh": ["Sofia Marsh"], "send it with a copy to Tom": ["Tom"], "cc tom@x.example please": ["tom@x.example"], "include Tom in the reply": ["Tom"], "Copy Tom, Priya and Omar on that": ["Tom", "Priya", "Omar"],
                       "loop in the lawyer": [], "add a line about the budget": [], "include the numbers in the mail": [], "copy that into a new mail": [], "bring it to the meeting": [], "tell Tom to loop in Priya": [], "keep it short": [], "add that Thursday is better": [], "put the attachments in the Harbor folder": [], "keep her posted": [], "write Tom that he should add Priya to the thread": []}.items():
        got = maildesk.copied(said); check(f"in copy: {said}", got == want, got)
    for said, want in {"reply to everyone except Priya": ["Priya"], "reply all but leave Tom out": ["Tom"], "answer all of them, not Omar": ["Omar"], "take Priya off the thread": ["Priya"], "leave the numbers out": [], "actually take Tom off again": ["Tom"], "tell her to leave Tom out of it": [], "reply all without Tom and Priya, I'm in": ["Tom", "Priya"]}.items():
        got = maildesk.left_out(said); check(f"not him: {said}", got == want, got)
    for said, want in {"reply all, I'm in": True, "tell everybody I'm in": True, "answer everyone that Friday works": True, "say yes to all of them": True, "reply that everyone is coming": False, "reply that Thursday works": False, "don't reply all, just tell him yes": False, "only to her: that works": False, "tell them I'm in": None, "let both of them know": None, "reply to all": True,
                       "tell her we all agree": False, "Tom's asking who's in for the offsite. Reply to all, I'm in.": True, "Everybody is coming. Reply that it works.": False}.items():
        got = maildesk.everyone(said); check(f"to everybody: {said}", got is want or want is None and got in (None, True), got)
    for said, want in {"actually take tom off again": dict(without=["Tom"]), "also cc priya nair": dict(to=["Priya Nair"]), "add tom and priya to the mail": dict(to=["Tom", "Priya"]), "leave anna berger out": dict(without=["Anna Berger"]), "take the numbers out": None, "copy that": None, "take my coat off": None, "add the budget to it": None, "cc tom and say hello": None, "take off": None}.items():
        got = maildesk.only_people(said); check(f"only that: {said}", got == want, got)
    s = lambda act="reply", **k: dict(k, do="mail", act=act, text="x")
    got = tried(s(all=True), "Tom's asking who's in for the offsite. Reply to him and Priya both, I'm in."); check("to him and Priya: Priya gets it, and nobody he did not name", got["cc"] == ["Priya"] and not got.get("all"), got)
    for said, want in {"reply to Tom and Priya that I'm in": ["Tom", "Priya"], "answer her and Omar: yes": ["Omar"], "reply to him and say thanks": [], "reply to Anna and forward it to Tom": [], "tell him and her": [], "reply to her and attach the file": []}.items():
        got = maildesk.also_to(said); check(f"it goes to: {said}", got == want, got)
    got = tried(s(), "loop in Tom"); check("Tom is not forgotten, and those in the conversation stay in it", got["cc"] == ["Tom"] and got["all"], got)
    got = tried(s(all=True), "reply that Thursday works"); check("a model that answers everybody by itself answers one", not got["all"], got)
    got = tried(s(), "reply all, I'm in"); check("a model that forgets the others is put right", got.get("all") is True, got)
    got = tried(s(all=True), "reply that everybody here is fine with it"); check("everybody in what the mail says is not everybody it goes to", not got["all"], got)
    got = tried(s(), "forward this to Tom Reed, tell him it's his now"); check("passed on is no answer", str(got).startswith("NO") and "act forward" in got, got)
    got = tried(s("forward", to="Tom"), "loop in Tom"); check("into the conversation is not passed on", str(got).startswith("NO") and "act reply" in got, got)
    got = tried(s("forward", to="Tom"), "reply that it works"); check("an answer is not passed on", str(got).startswith("NO"), got)
    got = tried(s("forward", to="Tom Reed"), "send this on to Tom and cc Priya"); check("passed on with a copy", got["to"] == "Tom Reed" and got["cc"] == ["Priya"], got)
    got = tried(s(), "tell her I'm looking forward to it"); check("looking forward passes nothing on", isinstance(got, dict) and not got.get("cc"), got)
    got = tried(s(cc=["Tom Reed"]), "reply yes and cc Tom"); check("nobody is in copy twice", got["cc"] == ["Tom Reed"], got)
    got = tried(s(), "reply to everyone except Priya: I'm in"); check("everybody but one", got.get("all") is True and got["without"] == ["Priya"], got)
    got = tried(s("write", to="Priya"), "write Priya the slides are done, then reply to Lena and cc Tom"); check("two mails: the copy does not go to the wrong one", not got.get("cc"), got)
    got = tried(s(), "reply yes and bcc Sofia"); check("hidden is hidden", got.get("bcc") == ["Sofia"] and not got.get("cc"), got)
    d = maildesk.Draft([("Sofia Marsh", "s@x"), ("Tom Reed", "t@x"), ("Priya Nair", "p@x"), ("Omar", "o@x")], "Re: Plan", "The file is attached.", copies={"t@x", "p@x"}, hidden={"o@x"})
    got = maildesk.card(d); check("the card has all four of them, and who is in copy", got == "Sofia Marsh (s@x), in copy Tom Reed (t@x), Priya Nair (p@x), Omar (o@x) [bcc]", got)
    check("it says that nothing is attached", "nothing is attached" in maildesk.body(d) and "[attached: a.pdf]" in maildesk.body(maildesk.Draft(d[0], d[1], d[2], files=["a.pdf"])), maildesk.body(d))
    check("somebody who is missing, and somebody too many", "Lena" in maildesk.owed(d, ["Lena"]) and "Tom Reed" in maildesk.owed(d, (), ["Tom"]) and not maildesk.owed(d, ["Tom"], ["Lena"]), maildesk.owed(d, ["Lena"]))
    other = maildesk.Draft(*d, copies={"t@x"}, hidden={"o@x"}); check("another kind of copy is another draft", d != other and d == maildesk.Draft(*d, copies={"t@x", "p@x"}, hidden={"o@x"}), other)


def mail(name, subject, text, hours, talk, mine=False, answered=False, at=None):
    return Mail(f"{talk}.{hours}", name, name.casefold().replace(" ", ".") + "@x.example", "", subject, at or NOW - dt.timedelta(hours=hours), True, answered, "", [], text, mine, talk)


LIST = [mail("Anna Berger", "Can we meet on Thursday?", "Hi Robin,\n\nwould Thursday at 11 work for the budget talk? I need to book the room today, so please let me know before five.\n\nThanks\nAnna", 1, 1), mail("Sofia Marsh", "Numbers for the board", "Robin, can you send me the final headcount number by the end of today? The board pack closes tonight.\n\nSofia", 2, 2),
        mail("Priya Nair", "Slides", "Hi Robin, both files are attached. No need to answer, just so you have them.", 2, 3), mail("Tom Reed", "Offsite: who is in?", "I need a yes or no from each of you by tomorrow noon.\n\nTom", 19, 4), mail("Omar Haddad", "Bike for sale", "The bike is still there. Do you want to come by on Saturday?", 16, 5),
        mail("Lena Hofmann", "Invoice", "Attached is our invoice.", 40, 6), mail("Maya Lind", "Lunch?", "Lunch on Friday?", 30, 7), mail("Robin Vale", "Re: Lunch?", "Friday is good.", 28, 7, True), mail("Robin Vale", "Keys", "Can you bring the keys on Monday?", 50, 8, True), mail("DHL", "Parcel", "Will you be home?", 3, 9)._replace(mail="noreply@dhl.example")]


def waits():
    asks, rest = maildesk.waiting(LIST, NOW); got = [a.mail.name for a in asks]
    check("all four who wait, the most urgent first, and nobody who wants nothing", got == ["Tom Reed", "Anna Berger", "Sofia Marsh", "Omar Haddad"] and rest == 2, (got, rest))
    check("until when", [a.due and f"{a.due:%d %H:%M}" for a in asks] == ["30 12:00", "30 17:00", "30 18:00", None], [(a.mail.name, a.due) for a in asks])
    said = maildesk.tell(asks, rest, NOW); check("each of them by name", all(n in said for n in ("Anna Berger", "Sofia Marsh", "Tom Reed", "Omar Haddad")) and said.startswith("4 people wait") and "Priya" not in said, said)
    many = [mail(f"Person {chr(65 + n)}", "Q", "Can you confirm?", n + 1, 100 + n) for n in range(12)]; said = maildesk.tell(*maildesk.waiting(many, NOW), NOW); check("twelve are all named", all(f"Person {chr(65 + n)}" in said for n in range(12)), said)
    check("nobody is nobody", maildesk.tell(*maildesk.waiting(LIST[5:6], NOW), NOW).startswith("Nobody is waiting"), "")
    check("what nobody answered him", [a.mail.subject for a in maildesk.silent(LIST, NOW)] == ["Keys"], maildesk.silent(LIST, NOW))
    at = lambda h, m=0: NOW.replace(hour=h, minute=m); said = maildesk.day(asks, [("Stand-up", at(9, 30), at(9, 45)), ("Budget review", at(15), at(16))], NOW)
    spots = [said.find(x) for x in ("Budget review", "Anna Berger", "Sofia Marsh", "Omar")]; check("the day by the clock: the meeting at 3, before 5, by tonight, and then what has no time", -1 not in spots and spots == sorted(spots) and "Stand-up" not in said, said)
    for text, want in {"by tomorrow noon": "31 12:00", "before five": "30 17:00", "by Friday": "01 18:00", "by the end of today": "30 18:00", "before 3 pm": "30 15:00", "by 15 January": "15 18:00", "until we meet again": None, "by the way": None, "due on 4 January": "04 18:00", "asap": "30 18:00", "by train": None, "before Monday at 9": "04 09:00"}.items():
        got = maildesk.due_of(text, NOW); check(f"until when: {text}", (got and f"{got:%d %H:%M}") == want, got)
    for said in ("who is still waiting for an answer from me", "who's waiting on me", "who do i still owe an answer", "anybody waiting on me in here", "which ones do i have to get back to", "what needs an answer today", "who do i need to get back to", "is anyone waiting for a reply from me", "which emails have i not answered yet"):
        check(f"asked: {said}", maildesk.WHO_WAITS.fullmatch(said))
    for said in ("what needs me today in order", "go through my inbox with me", "what's urgent in my inbox", "what's burning in my inbox", "catch me up on my mail", "what should i answer first", "anything urgent in there", "sort my inbox by what's urgent"):
        check(f"the morning: {said}", maildesk.MORNING.fullmatch(said))
    for said in ("who has not answered me yet", "who still owes me an answer", "who am i still waiting for", "who hasn't replied yet"): check(f"the others: {said}", maildesk.OTHERS.fullmatch(said))
    for said in ("who is waiting outside", "what needs to be painted", "what's important in life", "who answered the phone", "what should i cook first", "who is waiting for the bus", "what needs fixing here", "what's on fire", "anyone waiting for a table", "what needs an answer in this quiz"):
        check(f"something else: {said}", not any(r.fullmatch(said) for r in (maildesk.WHO_WAITS, maildesk.MORNING, maildesk.OTHERS)))


def how():
    mine = [mail("Robin Vale", "Re: a", t, n, n, True)._replace(to=to) for n, (t, to) in enumerate([("Hi Sofia, first draft is 41.\n\nRobin", "sofia@x"), ("Friday is good. See you there!\n\nRobin", "maya@x"), ("Hi Tom,\n\nI will bring them.\n\nRobin", "tom@x"), ("Hi Priya, thanks!\n\nRobin", "priya@x"), ("Dear Ms Falk,\n\nI will be at home.\n\nKind regards\nRobin Vale", "falk@x")])]
    s = maildesk.style(mine, "", "Robin Vale"); check("how he greets and ends", s and s.greet == "Hi {name}," and s.close == "Robin" and s.of == 5, s)
    s2 = maildesk.style(mine, "falk@x", "Robin Vale"); check("to her he writes in another way", s2.greet == "Dear {name},", s2)
    short = [mail("Robin Vale", "Re: x", "Thanks, got it.\n\nRobin", 50 + n, 50 + n, True) for n in range(12)]
    check("a dozen short thanks do not take his greeting away", maildesk.style(mine + short, "", "Robin Vale").greet == "Hi {name},", maildesk.style(mine + short, "", "Robin Vale"))
    line = maildesk.described(s); check("what a model gets is the count, and nothing out of his mails", "Hi {name}," in line and not any(x in line for x in ("41", "Friday", "Sofia", "home")), line)
    check("his name is put under it once", maildesk.finished("Thursday works.", s) == "Thursday works.\n\nRobin" and maildesk.finished("Thursday works.\n\nRobin", s) == "Thursday works.\n\nRobin" and maildesk.finished("Works.\n\nBest,\nRobin", s) == "Works.\n\nBest,\nRobin", maildesk.finished("Works.\n\nBest,\nRobin", s))
    check("nor twice in one line", maildesk.finished("I am away that day. Robin", s) == "I am away that day.\n\nRobin", maildesk.finished("I am away that day. Robin", s))
    from pathlib import Path; two = [Path("Harbor slides.pdf"), Path("Harbor budget.pdf")]
    for said, want in {"attach the Harbor budget from Priya": ["Harbor budget.pdf"], "send her the slides": ["Harbor slides.pdf"], "attach the Harbor files": ["Harbor slides.pdf", "Harbor budget.pdf"], "attach what Priya sent": ["Harbor slides.pdf", "Harbor budget.pdf"], "pull the second PDF into a new mail": ["Harbor budget.pdf"], "the last file": ["Harbor budget.pdf"]}.items():
        got = [p.name for p in maildesk.chosen(two, said)]; check(f"which file: {said}", got == want, got)
    check("not when he says how it ends", maildesk.finished("Works.", s, "reply that it works, don't sign it") == "Works.")
    none = maildesk.style([m._replace(text=m.text.rpartition("\n\n")[0]) for m in mine], "", "Robin Vale"); check("where the program signs for him, his name does not stand there twice", maildesk.finished("Works.\n\nRobin", none, "", "Robin Vale\nNordlicht") == "Works." and maildesk.finished("Works.", none, "", "") == "Works.", (none, maildesk.finished("Works.\n\nRobin", none, "", "Robin Vale\nNordlicht")))
    check("from one mail nothing is learned", maildesk.style(mine[:1], "", "Robin Vale") is None)


def later():
    for said, want in {"if she has not answered by thursday remind me": dict(when="thursday"), "if lena hasn't replied by friday at noon remind me": {"from": "lena", "when": "friday at noon"}, "remind me on monday if tom has not written back": {"from": "tom", "when": "monday"}, "remind me if she doesn't answer by thursday": dict(when="thursday"),
                       "if i don't hear back from anna berger by tomorrow remind me": {"from": "anna berger", "when": "tomorrow"}, "remind me to answer her by thursday": None, "if it rains remind me": None, "if she has not answered remind me": None, "if she has not answered in two days remind me": dict(when="two days")}.items():
        got = maildesk.if_silent(said); check(f"later: {said}", got == want, got)
    for text, want in {"thursday": "31 16:00", "friday at noon": "01 12:00", "two days": "01 16:00", "tomorrow": "31 16:00", "end of the week": "01 16:00", "3 hours": "30 13:00", "2027-01-05 10:30": "05 10:30"}.items():
        got = maildesk.until_when(text, NOW); check(f"reminded: {text}", f"{got:%d %H:%M}" == want, got)
    wait, since = dict(mail="lena@x", subject="Re: Invoice 118"), NOW.timestamp(); new = lambda subject, h: mail("Lena", subject, "x", h, 1)._replace(mail="lena@x")
    check("she answered, she wrote about something else, she did not", [maildesk.heard_from(x, wait, since) for x in ([new("RE: Invoice 118", -2)], [new("Photos", -2)], [new("Re: Invoice 118", 2)], [])] == ["yes", "other", "no", "no"])
    text = "Subject: Invitation: Planning\nContent-Type: multipart/alternative; boundary=b\n\n--b\nContent-Type: text/plain\n\nx\n--b\nContent-Type: text/calendar; method=REQUEST\n\nBEGIN:VCALENDAR\nMETHOD:REQUEST\nBEGIN:VTIMEZONE\nBEGIN:STANDARD\nDTSTART:19700101T000000\nEND:STANDARD\nEND:VTIMEZONE\nBEGIN:VEVENT\nSUMMARY:Planning\\, part 2\nDTSTART:20270105T090000\nDTEND:20270105T100000\nORGANIZER;CN=Sofia Mar\n sh:mailto:sofia@x.example\nLOCATION:Room 4\nEND:VEVENT\nEND:VCALENDAR\n--b--\n"
    got = maildesk.invitation(message_from_string(text, policy=policy.default)); check("an invitation: what, when, who", got and (got.title, got.start, got.end, got.name, got.mail, got.place) == ("Planning, part 2", dt.datetime(2027, 1, 5, 9), dt.datetime(2027, 1, 5, 10), "Sofia Marsh", "sofia@x.example", "Room 4"), got)
    check("one that was called off is none", maildesk.invitation(message_from_string(text.replace("METHOD:REQUEST", "METHOD:CANCEL"), policy=policy.default)) is None)
    for said, want in {"accept the invitation": "accept", "accept it": "accept", "decline the meeting please": "decline", "accept it tentatively": "maybe", "accept the cookies": None, "accept the changes": None, "decline the call": "decline"}.items():
        got = next((k for k, r in maildesk.INVITED if r.fullmatch(said)), None); check(f"invited: {said}", got == want, got)


def owing():
    """Who owes whom: a reminder that waits for the wrong one is a wrong statement said as right."""
    for said, want in {"Remind me if Anna Bergmann hasn't got her answer by Thursday.": True, "Remind me if Anna Berger still hasn't heard back by tomorrow.": True, "remind me if I haven't answered Tom by Friday": True, "if she has not heard from me by Monday, remind me": True, "remind me tomorrow if Omar is still waiting for my reply": True, "remind me if I still haven't replied to her by noon": True,
                       "if she hasn't answered by Thursday, remind me": False, "remind me if I haven't heard back from Anna by tomorrow": False, "remind me on Monday if Tom has not written back": False, "if I don't get an answer from Lena by Friday, remind me": False, "remind me if he hasn't got back to me by Friday": False, "remind me if she hasn't replied to me": False, "remind me if I haven't got her answer by Thursday": False}.items():
        got = maildesk.he_owes(said); check(f"he owes the answer: {said}", bool(got) == want, got)
    at = lambda h: NOW + dt.timedelta(hours=h); M = lambda who, to, h, mine: mailstore.Mail(f"m{h}", "x", who, to, "Your contract", at(h), True, False, f"t{h}", [], "", mine, "")
    wait = dict(name="Anna", mail="anna@x", subject="Your contract", mine=True)
    check("his own answer ends it", maildesk.heard_from([M("anna@x", "me@x", -5, False), M("me@x", "Anna <anna@x>", 1, True)], wait, at(-5).timestamp()) == "yes")
    check("a new mail of hers does not", maildesk.heard_from([M("anna@x", "me@x", 1, False)], wait, at(-5).timestamp()) == "no")
    check("nor his mail to somebody else", maildesk.heard_from([M("me@x", "Tom <tom@x>", 1, True)], wait, at(-5).timestamp()) == "no")


def rings():
    """The reminder has come: his mail is looked at first."""
    import app, when
    from types import SimpleNamespace as Fake
    for came, want in {"yes": None, "no": 'Lena Hofmann has not answered yet: "Invoice"', "other": 'Lena Hofmann has not answered yet: "Invoice"', "": 'Look whether Lena Hofmann has answered: "Invoice"'}.items():
        said, quiet = [], []; t = dict(at=1.0, what='Look whether Lena Hofmann has answered: "Invoice"', kind="reminder", mail=dict(name="Lena Hofmann", mail="lena@x", subject="Invoice", since=1.0))
        s = Fake(host=Fake(addons=dict(mailweb=Fake(answered=lambda wait: came)), log=lambda *a, **k: None), timers=Fake(quiet=quiet.append), log=lambda *a, **k: None, call_out=lambda what, late, t, full=False: what, rings=lambda: None, state="idle", push=lambda **m: said.append(m.get("text")), unseen=())
        app.Session.ring(s, t["what"], 0, t); check(f"reminded, and his mail says {came or 'nothing'!r}", (said == [want]) if want else not said and quiet == [t], (said, quiet))
    said, quiet = [], []; t = dict(at=1.0, what="x", kind="reminder", mail=dict(name="Lena Hofmann", mail="lena@x", subject="Invoice", since=1.0, mine=True)); s.host = Fake(addons=dict(mailweb=Fake(answered=lambda wait: "no")), log=lambda *a, **k: None); s.push = lambda **m: said.append(m.get("text"))
    app.Session.ring(s, "x", 0, t); check("his own answer is missing: it says so, and not that she owes one", said == ['You have not answered Lena Hofmann yet: "Invoice"'], said)
    check("it survives a restart", when.sound(t) == t, when.sound(t))
    try: when.sound(dict(t, mail=dict(name="x"))); bad_ = True
    except ValueError: bad_ = False
    check("one with half of it missing does not", not bad_)


if __name__ == "__main__":
    for part in (who, waits, how, later, owing, rings):
        print("==", part.__name__); part()
    print(f"maildesk: {good} good" + f", {bad} bad" * bool(bad)); sys.exit(bool(bad))
