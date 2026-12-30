"""What is read out of Thunderbird's own files, and what comes of it: who is meant, which mail fits, what nobody has answered, and his calendar. On files made here, with invented people.
Also classic Outlook, on a stand-in with the names of its documented object model. Nothing is opened and no mail program is needed.

    python lab/mailapp_test.py
"""
from here import LAB, ROOT, SCRATCH
import datetime as dt, shutil, sqlite3, sys, tempfile
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import mailapp, mailstore, mailweb, pilot
from pc import Trouble
good = bad = 0
NOW = dt.datetime.now().replace(hour=12, minute=0, second=0, microsecond=0)


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


def says(f, *a, **k):
    try: return f(*a, **k)
    except (Trouble, pilot.Stop) as e: return f"NO: {e}"
    except pilot.No: return "NO: he said no"


ANNA, OTHER, LENA, LENS, ROBIN = ("Anna Berger", "anna.berger@nordlicht.example"), ("Anna Bergmann", "anna.bergmann@kanzlei.example"), ("Lena Hofmann", "lena@papier.example"), ("Lena Ortiz", "lena@studio.example"), ("Robin Vale", "robin@vale.example")
LIST = [   # who, subject, text, files, hours ago, talk, answered, folder
    (ANNA, "Can we meet on Thursday?", "Would Thursday at 11 work? Please tell me before five.", "", 3, 1, False, 1), (OTHER, "Your contract", "One signature is missing.", "", 30, 2, False, 1),
    (LENA, "Invoice 2026-118", "Attached is our invoice.", "Invoice 2026-118.pdf\nTerms.pdf", 40, 3, False, 1), (LENS, "Photos", "The invoice follows next week.", "", 20, 4, False, 1),
    (("Nike", "news@nike.example"), "Answer today", "40% off", "", 2, 5, False, 1), (("Shop", "no-reply@shop.example"), "Urgent", "Rate us", "", 2, 6, False, 1),
    (OTHER, "Appointment", "Is Monday fine?", "", 50, 7, False, 1), (ROBIN, "Re: Appointment", "Monday is fine. Robin", "", 45, 7, False, 2), (LENA, "Price list", "New prices.", "", 60, 8, True, 1), (ANNA, "Old invoice", "invoice thrown away", "", 1, 9, False, 3)]


def index(home, wal=False):
    """The tables of Thunderbird's index as its source sets them up (GlodaDatastore), as far as they are read."""
    f = home / "global-messages-db.sqlite"; f.unlink(missing_ok=True); db = sqlite3.connect(f)
    if wal: db.execute("pragma journal_mode=wal")
    db.executescript("""create table folderLocations (id integer primary key, folderURI text, dirtyStatus integer, name text, indexingPriority integer);
        create table messages (id integer primary key, folderID integer, messageKey integer, conversationID integer, date integer, headerMessageID text, deleted integer default 0, jsonAttributes text, notability integer);
        create table attributeDefinitions (id integer primary key, attributeType integer, extensionName text, name text, parameter blob); 
        create table identities (id integer primary key, contactID integer, kind text, value text, description text, relay integer); create table contacts (id integer primary key, name text);
        create table messagesText_content (docid integer primary key, c0body, c1subject, c2attachmentNames, c3author, c4recipients);
        insert into folderLocations values (1,'imap://robin@mail.example/INBOX',0,'Inbox',1),(2,'imap://robin@mail.example/Sent',0,'Sent',1),(3,'imap://robin@mail.example/Trash',0,'Trash',1);
        insert into attributeDefinitions values (43,0,'built-in','from',null),(58,0,'built-in','star',null),(59,0,'built-in','read',null),(60,0,'built-in','repliedTo',null);""")
    who = {}
    for n, ((name, mail), subject, text, files, ago, talk, done, folder) in enumerate(LIST, 1):
        if mail not in who:
            who[mail] = len(who) + 1; db.execute("insert into identities values (?,?,'email',?,'',0)", (who[mail], who[mail], mail)); db.execute("insert into contacts values (?,?)", (who[mail], "" if name == "Anna Berger" else name))
        db.execute("insert into messages values (?,?,?,?,?,?,0,?,0)", (n, folder, n, talk, int((NOW - dt.timedelta(hours=ago)).timestamp() * 1e6), f"m{n}@x.example", f'{{"59":true,"60":{str(done).lower()}}}'))
        db.execute("insert into messagesText_content values (?,?,?,?,?,?)", (n, text, subject, files, f"{name} <{mail}> {name if n % 2 else 'undefined'}", "Robin Vale <robin@vale.example>"))
    db.commit(); (home / "prefs.js").write_text('user_pref("mail.identity.id1.useremail", "robin@vale.example");\n')
    return db


def bird():
    home = Path(tempfile.mkdtemp(dir=SCRATCH)); b = mailstore.Thunderbird(home)
    for wal in (False, True):
        db = index(home, wal)                   # with wal, everything stands in the -wal file only, and the program still has it open
        if not wal: db.close()
        got = says(b.mails); how = " while it is open and not put in order yet" if wal else ""
        check("all mails but the thrown away one are read" + how, len(got) == 9 and got[0].subject == "Answer today", got)
    before = {p.name: p.read_bytes() for p in home.iterdir() if not p.name.endswith("-shm")}; b.mails(); check("nothing of it is changed", before == {p.name: p.read_bytes() for p in home.iterdir() if not p.name.endswith("-shm")})
    check("the ones of a name", {m.mail for m in b.mails("Lena")} == {LENA[1], LENS[1]}, b.mails("Lena"))
    best = mailstore.best(b.mails("Lena"), "Lena", "invoice"); check("the invoice from Lena is the one that is an invoice", [m.subject for m in best] == ["Invoice 2026-118"], best)
    check("a bill is an invoice", [m.subject for m in mailstore.best(b.mails(), "", "bill")][:1] == ["Invoice 2026-118"])
    check("unanswered: people only, and nothing he wrote back to", [m.subject for m in mailstore.unanswered(b.mails(), NOW)] == ["Can we meet on Thursday?", "Photos", "Your contract", "Invoice 2026-118"], mailstore.unanswered(b.mails(), NOW))
    people = b.people(); one = lambda n: says(mailstore.the_one, n, people)
    check("Anna Berger is not Anna Bergmann", one("Anna Berger").mail == ANNA[1] and one("anna bergmann").mail == OTHER[1], (one("Anna Berger"), one("anna bergmann")))
    check("Anna alone is asked about, with both addresses", str(one("Anna")).startswith("NO: there are 2") and ANNA[1] in one("Anna") and OTHER[1] in one("Anna"), one("Anna"))
    check("a name that was misheard is asked about, never taken", str(one("Anna Burger")).startswith("NO: there is no Anna Burger") and "Anna Berger" in one("Anna Burger"), one("Anna Burger"))
    who = lambda said, p: says(mailstore.sure_of, one(p), people, said)
    check("he said Anna and the brain chose one: he is asked", "Anna Berger" in str(who("write Anna that the contract is signed", "Anna Bergmann")) and "Ask him which" in who("write Anna that the contract is signed", "Anna Bergmann"), who("write Anna that the contract is signed", "Anna Bergmann"))
    check("he said which one: he is not", who("tell Anna Berger I'll be late", "Anna Berger") is None and who("the one at Bergmann", "Anna Bergmann") is None and who("tell her I'll be late", "Anna Berger") is None)
    check("somebody unknown gets nothing", str(one("Peter Stone")).startswith("NO: there is no Peter Stone"), one("Peter Stone"))
    check("how he sounds comes from his own mails", [m.text for m in b.own(OTHER[1])] == ["Monday is fine. Robin"], b.own())
    web = Fake(of=mailweb.Mailweb.of, terppilot=Fake(goal="find the mail from Anna"), host=Fake())
    bird = mailapp.Bird(web)
    bird.files_ = b
    live = mailstore.Mail("", *ANNA, "", "Printer docket", NOW, True, False, "", [], "Ticket 197", False, "")
    bird.on_screen = lambda: [live]
    row = Fake(CurrentAutomationId="threadTree-row0", CurrentName="Anna Smith <anna.smith@example.org>, 4:21 PM, Cargo slip, Unread", CurrentIsOffscreen=False, CurrentIsEnabled=True)
    bird.main, bird.part = lambda: (dict(window_id=1), row), lambda e, name: row
    bird.parts = lambda tree, key, role: [row] if role == 50007 else []
    web.host.desktop = Fake(shy=lambda hwnd: False)
    result = says(bird.find, {"from": "Anna Smith", "words": "cargo slip"})
    check("a visible Thunderbird card not yet in the store", "Cargo slip" in result and "Anna Smith" in result, result)
    result = says(bird.find, {"from": "Anna"})
    check("even when the store has another Anna, mention the visible one", "Anna Smith" in result and "Anna Berger" in result and "?" in result, result)
    bird.displayed_rows = lambda *a: []
    opened = []
    bird.show = opened.append
    quick = mailweb.Mailweb(web.host)
    quick.app.bird.files_ = b
    step = quick.quick("find the email from anna yesterday", Fake(app="thunderbird.exe"))
    check("yesterday is a date, not a surname", step and step.get("from") == "anna" and step.get("when") == "yesterday", step)
    result = says(bird.find, {"from": "Anna Berger", "words": "docket", "sure": True})
    check("an open mail not yet in the index, without opening an empty mid", "Printer docket" in result and not opened, result)
    result = says(bird.find, {"from": "Anna", "sure": True, "newest": True})
    check("even with Anna's mail on screen ask which Anna", "Anna Berger" in result and "Anna Bergmann" in result and not opened, result)
    result = says(bird.find, {"from": "Anna Bergmann", "words": "docket", "sure": True})
    check("a visible namesake never matches a different person", result.startswith("NO:") and not opened, result)
    db.close()
    box = home / "Mail" / "Local Folders"; box.mkdir(parents=True); one = f"From: {LENA[0]} <{LENA[1]}>\nSubject: Invoice 2026-118\nMessage-ID: <m3@x.example>\n\nAttached.\n"
    (box / "Archives").write_bytes(f"From - x\nFrom: Shop <no-reply@shop.example>\nSubject: FW\nMessage-ID: <other@x.example>\nContent-Type: message/rfc822\n\n{one}\n".encode()); (box / "Inbox").write_bytes(f"From - x\n{one}\n".encode())
    app = Fake(store=b); got = mailapp.Bird.raw(app, next(m for m in b.mails() if m.subject == "Invoice 2026-118")); check("the files come from the mail itself, not from one that has it inside", got is not None and got["subject"] == "Invoice 2026-118", got and got["subject"])
    bird.on_screen = lambda: []
    (box / "Inbox").write_bytes((f"From - x\nFrom: {ANNA[0]} <{ANNA[1]}>\nSubject: Northbound\nDate: Mon, 09 Mar 2026 12:00:00 +0000\n\nBlue ticket 198.\n"
                                 f"From - x\nX-Mozilla-Status: 0008\nFrom: {OTHER[0]} <{OTHER[1]}>\nSubject: Northbound\n\nErased.\n").encode())
    result = says(bird.find, {"from": "Anna", "words": "Northbound"})
    check("unindexed local mail is read, not opened; deleted mail stays out", "Blue ticket 198" in result and "Erased" not in result and not opened, result)
    result = says(bird.find, {"from": "Anna", "words": "Northbound", "when": "2026-02-01"})
    check("mail in another month isn't returned", result.startswith("NO:") and not opened, result)
    keys = []; app.web = Fake(says=lambda t: t); app.key = lambda x, k: keys.append(k)
    one = Fake(id="1", mail="a@x.example", read=False, subject="A"); app.at = lambda step: (None, None, one); app.focus = lambda tab: None; app.mails = lambda mail: [one]; app.until = lambda test, wait: test()
    got = says(mailapp.Bird.unread, app, {}); check("an unread mail is not made a read one by asking for unread", not keys and "already" in got, (keys, got))
    app.key = lambda x, k: (keys.append(k), setattr(one, "read", not one.read)); one.read = True; got = says(mailapp.Bird.unread, app, {}); check("a read one is marked", keys == ["m"] and not one.read and "marked" in got, (keys, got))
    c = home / "calendar-data"; c.mkdir(); db = sqlite3.connect(c / "local.sqlite")
    db.executescript("""create table cal_events (cal_id text, id text, title text, flags integer, event_start integer, event_end integer, event_start_tz text, event_end_tz text, recurrence_id integer, ical_status text);
        create table cal_properties (item_id text, key text, value blob); create table cal_recurrence (item_id text, icalString text); create table cal_attendees (item_id text, icalString text);""")
    us = lambda t: int(t.timestamp() * 1e6); at = NOW.replace(hour=15)
    db.execute("insert into cal_events values ('c','a','Budget; review, twice',6,?,?,'UTC','UTC',null,null)", (us(at), us(at + dt.timedelta(hours=1)))); db.execute("insert into cal_attendees values ('a','ATTENDEE;PARTSTAT=ACCEPTED:mailto:tom@x.example')"); db.execute("insert into cal_properties values ('a','LOCATION','Room 4')")
    db.execute("insert into cal_events values ('c','b','Stand-up',16,?,?,'UTC','UTC',null,null)", (us(at.replace(hour=9)), us(at.replace(hour=9, minute=15)))); db.execute("insert into cal_recurrence values ('b','RRULE:FREQ=DAILY;COUNT=5')")
    utc = lambda d: int(dt.datetime(d.year, d.month, d.day, tzinfo=dt.timezone.utc).timestamp() * 1e6); db.execute("insert into cal_events values ('c','d','Holiday',8,?,?,'floating','floating',null,null)", (utc(NOW + dt.timedelta(2)), utc(NOW + dt.timedelta(3)))); db.commit()
    import ics
    cal = ics.Calendar(b.ical()[0].encode()); got = cal.between(int(NOW.replace(hour=0).timestamp()), int((NOW + dt.timedelta(3)).replace(hour=0).timestamp()))
    check("the calendar: a title with signs in it, a place, a series and a whole day", [e.name for e in got].count("Stand-up") == 3 and any(e.name == "Budget; review, twice" and e.where == "Room 4" and e.start == at.timestamp() for e in got) and any(e.whole and e.name == "Holiday" for e in got) and not cal.odd, got)
    db.close(); shutil.rmtree(home, ignore_errors=True)


class Many(list):
    Count = property(len)
    def Item(s, n): return s[n - 1]
    def Restrict(s, rule): s.rule = rule; return s
    def Sort(s, *a): pass
    def GetFirst(s): s.at = 0; return s[0] if s else None
    def GetNext(s): s.at += 1; return s[s.at] if s.at < len(s) else None
    def ResolveAll(s): return True
    def Add(s, who):
        if Path(who).is_absolute(): return s.append(Fake(FileName=Path(who).name))          # a file, among the attachments
        m = mailstore.sender(who); s.append(Fake(Name=m[0], Address=m[1], AddressEntry=None, Type=1)); return s[-1]
    def Remove(s, n): del s[n - 1]


class Paper:
    """WordEditor of a mail: the part of Word that writes."""
    def __init__(s, item): s.item = item; s.a = s.b = 0; s.Find = Fake(ClearFormatting=lambda: None)
    Content = property(lambda s: Paper(s.item))
    def Range(s, a, b): return s
    def InsertBefore(s, text): s.item.Body = text.replace("\r", "\n") + s.item.Body
    def SetRange(s, a, b): s.a, s.b = a, b
    Text = property(lambda s: s.item.Body.replace("\n", "\r"), lambda s, v: setattr(s.item, "Body", s.item.Body[:s.a] + v.replace("\r", "\n") + s.item.Body[s.b:]))


class Item:
    def __init__(s, world, who=ROBIN, subject="", body="", to=(), sent=False, ago=0, files=(), cc=()):
        s.world, s.Class, s.Sent, s.EntryID, s.SenderName, s.SenderEmailAddress, s.SenderEmailType, s.Sender, s.Subject, s.Body, s.UnRead, s.ConversationID = world, 43, sent, f"E{id(s)}", *who, "SMTP", None, subject, body, False, subject
        s.To, s.cc, s.SentOn, s.ReceivedTime, s.GetInspector = "; ".join(n for n, _ in to), cc, *[NOW - dt.timedelta(hours=ago)] * 2, Fake(WordEditor=Paper(s)); s.Recipients = Many(Fake(Name=n, Address=m, AddressEntry=None, Type=1) for n, m in to)
        s.Attachments = Many(Fake(FileName=f, SaveAsFile=lambda p: Path(p).write_bytes(b"x")) for f in files); s.Parent = Fake(Store=Fake(GetRootFolder=lambda: Fake(Folders=Many([Fake(Name="Inbox"), world.archive]))))
    def Display(s): s.world.open = None if s.Sent else s; s.world.shown.append(s.Subject)
    def Reply(s): return Item(s.world, subject="RE: " + s.Subject, body="\n--\nRobin\n\nFrom: " + s.SenderName, to=[(s.SenderName, s.SenderEmailAddress)])
    def ReplyAll(s): r = s.Reply(); [r.Recipients.append(Fake(Name=n, Address=m, AddressEntry=None, Type=2)) for n, m in s.cc]; return r
    def Forward(s): return Item(s.world, subject="FW: " + s.Subject, body="\nFrom: " + s.SenderName)
    def Send(s): s.world.sent.append(([r.Address for r in s.Recipients], s.Subject, s.Body)); s.Sent = True; s.world.open = None
    def Move(s, folder): s.world.moved.append((s.Subject, folder.Name))
    def Save(s): s.world.kept.append(s.Subject)


def outlook():
    """Classic Outlook, by a stand-in for its interface."""
    world = Fake(sent=[], moved=[], kept=[], shown=[], open=None, archive=Fake(Name="Archive"), chosen=Many())
    inbox = Many([Item(world, ANNA, "Can we meet on Thursday?", "Would Thursday work?", [ROBIN], True, 3, cc=[OTHER]), Item(world, OTHER, "Your contract", "One signature is missing.", [ROBIN], True, 30), Item(world, LENA, "Invoice 2026-118", "Attached.", [ROBIN], True, 40, ["Invoice 2026-118.pdf"])])
    mine = Many([Item(world, ROBIN, "Re: Hello", "Sure, see you then. Robin", [ANNA], True, 90)]); at = NOW.replace(hour=15)
    meet = Fake(Subject="Budget review", Start=at, End=at + dt.timedelta(hours=1), IsRecurring=False, MeetingStatus=1, Organizer="Robin Vale", Recipients=Many([Fake(Name="Sofia Marsh", Type=1), Fake(Name="Tom Reed", Type=2), Fake(Name="Room 4", Type=3)]), Save=lambda: world.kept.append("meet"), Send=lambda: world.sent.append("meet"))
    theirs = Fake(meet.__dict__, Subject="Planning", MeetingStatus=3, Organizer="Sofia Marsh", Start=at + dt.timedelta(days=1, hours=1), End=at + dt.timedelta(days=1, hours=2)) if sys.version_info >= (3, 13) else Fake(**{**meet.__dict__, "Subject": "Planning", "MeetingStatus": 3, "Organizer": "Sofia Marsh", "Start": at + dt.timedelta(days=1, hours=1), "End": at + dt.timedelta(days=1, hours=2)})
    folders = {6: inbox, 5: mine, 9: Many([meet, theirs])}
    space = Fake(GetDefaultFolder=lambda n: Fake(Items=folders[n]), GetItemFromID=lambda i: next(x for x in [*inbox, *mine] if x.EntryID == i))
    app = Fake(GetNamespace=lambda n: space, ActiveWindow=lambda: None, ActiveExplorer=lambda: Fake(Selection=world.chosen, ActiveInlineResponse=None), ActiveInspector=lambda: Fake(CurrentItem=world.open) if world.open else None, CreateItem=lambda n: Item(world))
    asked, yes, folder = [], [True], Path(tempfile.mkdtemp(dir=SCRATCH)); (folder / "Invoices").mkdir()
    def approve(what, item="", many=()): asked.append(f"{what} | {item} | {' / '.join(many)}"); return yes[0](what) if callable(yes[0]) else yes[0]
    job = Fake(check=lambda: None, waited=0, report="", window=None); system = Fake(files=Fake(where=lambda n: [folder / n]), found=[], fresh=0)
    host = Fake(terppilot=job, approve=approve, system=system, desktop=Fake(windows=lambda: [dict(app_name="outlook.exe")]), addons={}); real = mailapp.undo.note; mailapp.undo.note = mailweb.undo.note = lambda *a, **k: None
    web = mailweb.Mailweb(host); web.app.outlook.app = lambda: app; web.app.bird.there = lambda: False; w = Fake(app="OUTLOOK.EXE", at=dict(window_id=1))
    do = lambda **k: says(web.serve, dict(k, do="mail"), w)
    got = do(act="find", **{"from": "Lena", "words": "invoice"}); check("Outlook: the invoice is found and opened", world.shown[-1:] == ["Invoice 2026-118"] and "Lena Hofmann" in got, got)
    world.chosen.append(inbox[0])
    got = do(act="reply", text="Thursday works. See you!"); d = world.open; check("a reply goes to the one who wrote, above his signature, and is not sent", d and [r.Address for r in d.Recipients] == [ANNA[1]] and d.Body.startswith("Thursday works. See you!\n\n--\nRobin") and not world.sent and "not sent" in got, (got, d and d.Body))
    got = do(act="redo", text="Thursday works!"); check("shorter: only his own text is another", world.open.Body.startswith("Thursday works!\n\n--\nRobin") and "See you" not in world.open.Body, world.open.Body)
    n, job.goal = len(asked), "send it, no wait, don't send it"; got = do(act="send"); check("taken back in the same breath: not sent, and not even asked", not world.sent and len(asked) == n and "not to send" in got, got); job.goal = ""
    yes[0] = False; got = do(act="send"); check("a no sends nothing", not world.sent and "said no" in got, got)
    yes[0] = True; got = do(act="send"); check("the yes names the person with the address, the subject and the text", f"{ANNA[0]} ({ANNA[1]})" in asked[-1] and "RE: Can we meet on Thursday?" in asked[-1] and "Thursday works!" in asked[-1] and world.sent and world.sent[-1][0] == [ANNA[1]], (asked[-1], world.sent))
    do(act="reply", text="I'm in.", all=True); check("everybody only when he says all", [r.Address for r in world.open.Recipients] == [ANNA[1], OTHER[1]])
    sent = len(world.sent); yes[0] = lambda what: world.open.Recipients.Add("Anna Bergmann <anna.bergmann@kanzlei.example>") or True
    got = do(act="send"); check("somebody added while he is asked: it is not sent", len(world.sent) == sent and "changed while I asked" in got, got); yes[0] = True; world.open = None
    got = do(act="write", to="Anna", subject="Contract", text="It is signed."); check("two Annas: nothing is written, he is asked", "there are 2 people called Anna" in got and world.open is None and len(world.sent) == sent, got)
    got = do(act="write", to="Anna Berger", subject="Late", text="Ten minutes late.", send=True); check("a new mail to the right Anna, one yes, sent once", len(world.sent) == sent + 1 and world.sent[-1][:2] == ([ANNA[1]], "Late"), (got, world.sent[-1]))
    more(world, web, job, do, asked, inbox, folder)
    world.chosen[:] = [inbox[2]]; got = do(act="files", to="Invoices"); got = do(act="files", to="Invoices"); check("files go into the folder he names, and nothing is written over", sorted(p.name for p in (folder / "Invoices").iterdir()) == ["Invoice 2026-118 (2).pdf", "Invoice 2026-118.pdf"], got)
    n = len(asked); do(act="archive"); check("the chosen mail is archived without a question", world.moved == [("Invoice 2026-118", "Archive")] and len(asked) == n, world.moved)
    move = lambda **k: says(web.serve, dict(k, do="event", act="move"), w); sent = len(world.sent)
    got = move(at="3 o'clock", when="tomorrow", tell=True); check("the 3 o'clock goes to tomorrow, those invited are told, and the question says it all", meet.Start == at + dt.timedelta(1) and meet.End == at + dt.timedelta(days=1, hours=1) and world.sent[-1] == "meet" and all(x in asked[-1] for x in ("Budget review", "Sofia Marsh, Tom Reed", "from 3 to 4 PM")) and "Room 4" not in asked[-1], (got, asked[-1]))
    got = move(title="Planning", when="tomorrow at 9", day="tomorrow"); check("a meeting that somebody else called is left alone", "only they can move it" in got and len(world.sent) == sent + 1, got)
    mailapp.undo.note = mailweb.undo.note = real; shutil.rmtree(folder, ignore_errors=True)


def more(world, web, job, do, asked, inbox, folder):
    """Who is in copy and who is not, files between mails, an answer that never came, an invitation, how he writes."""
    def said(goal, **k): job.goal = goal; got = do(**k); job.goal = ""; return got
    fresh = lambda n: (world.chosen.__setitem__(slice(None), [inbox[n]]), setattr(world, "open", None))
    who = lambda: [(r.Address, r.Type) for r in world.open.Recipients] if world.open else []
    fresh(1); sent = len(world.sent); got = said("reply that I will sign it and loop in Lena Hofmann", act="reply", text="I will sign it.", send=True)
    check("somebody to loop in, whom the model forgot: she is in copy, and the card says so", world.sent[sent:] and world.sent[-1][0] == [OTHER[1], LENA[1]] and f"in copy Lena Hofmann ({LENA[1]})" in asked[-1], (got, asked[-1], world.sent[sent:]))
    fresh(1); got = said("loop in Anna on this", act="reply", text="Anna, please see below."); check("two Annas: he is asked, and nothing is written", "there are 2 people called Anna" in got and world.open is None, got)
    fresh(1); got = said("loop in Lena Hofmann", act="forward", to="Lena Hofmann", text="fyi"); check("looped in is not passed on", "act reply" in got and world.open is None, got)
    fresh(1); got = said("forward this to Lena Hofmann", act="reply", text="fyi"); check("passed on is not an answer to the one who wrote", "act forward" in got and world.open is None, got)
    fresh(0); got = said("reply that Thursday works", act="reply", all=True, text="Thursday works."); check("a model that answers everybody by itself: only the one who wrote gets it", who() == [(ANNA[1], 1)], (got, who()))
    fresh(0); got = said("reply all, I'm in", act="reply", text="I'm in."); check("reply all, and the model forgets it: all of them", [m for m, _ in who()] == [ANNA[1], OTHER[1]], (got, who()))
    got = said("take Anna Bergmann off", act="copy", without="Anna Bergmann"); check("one is taken out of the draft", [m for m, _ in who()] == [ANNA[1]] and "not sent" in got, (got, who()))
    sent = len(world.sent); got = said("send it and cc Lena Hofmann", act="send"); check("send, with somebody in copy who is not in it yet: it is not sent without her", len(world.sent) == sent and "Lena Hofmann" in got and "not sent" in got, got)
    got = said("send it and cc Lena Hofmann", act="copy", to="Lena Hofmann", send=True); check("then with her", len(world.sent) == sent + 1 and world.sent[-1][0] == [ANNA[1], LENA[1]] and who() == [], (got, world.sent[-1]))
    fresh(0); got = said("reply with Lena's invoice attached and send it", act="reply", text="Attached.", send=True, attach=[{"from": "Lena Hofmann", "words": "invoice"}]); check("the file of another mail goes with it, and the card names it", "attached: Invoice 2026-118.pdf" in asked[-1] and len(world.sent) == sent + 2, (got, asked[-1]))
    fresh(0); said("reply that it is attached", act="reply", text="It is attached."); said("send it", act="send"); check("the text speaks of a file and there is none: the card says so", "nothing is attached" in asked[-1], asked[-1])
    got = said("send it to nobody", act="attach", **{"from": "Anna Bergmann"}); check("no draft, no file", "no mail is being written" in got, got)
    rows = Fake(list=[], again=lambda t: rows.list.append(t) or t, bare=lambda t: t); web.host.timers = rows; real = mailapp.undo.rings; mailapp.undo.rings = lambda *a, **k: None
    fresh(0); got = said("if Lena Hofmann has not answered by Thursday remind me", act="remind", when="Thursday", **{"from": "Lena Hofmann"}); check("a reminder that knows whose answer it waits for", rows.list and rows.list[0]["mail"]["mail"] == LENA[1] and "Lena Hofmann" in got, (got, rows.list))
    web.went = [ANNA[1]], "RE: Can we meet on Thursday?", 0; said("if she has not answered by Thursday remind me", act="remind", when="Thursday"); check("she is the one he wrote to last", rows.list[-1]["mail"]["mail"] == ANNA[1] and "Thursday?" in rows.list[-1]["mail"]["subject"], rows.list[-1])
    wait = dict(rows.list[-1]["mail"], since=(NOW + dt.timedelta(hours=1)).timestamp()); before = web.answered(wait); inbox.append(Item(world, ANNA, "Re: Can we meet on Thursday?", "Great.", [ROBIN], True, 0)); inbox[-1].ReceivedTime = NOW + dt.timedelta(hours=2); after = web.answered(wait); del inbox[-1]
    check("it looks whether she answered", (before, after) == ("no", "yes"), (before, after)); check("somebody he never had mail from: it does not claim to know", web.answered(dict(wait, mail="nobody@x.example")) == "", web.answered(dict(wait, mail="nobody@x.example"))); mailapp.undo.rings = real
    at = NOW + dt.timedelta(1); told = []; meet = Fake(Subject="Kick-off", Start=at, End=at + dt.timedelta(hours=1), AllDayEvent=False, Organizer="Anna Berger", Location="Room 2", Respond=lambda how, quiet: Fake(Send=lambda: told.append(how)))
    one = Item(world, ANNA, "Invitation: Kick-off", "Please join.", [ROBIN], True, 1); one.Class = 53; one.GetAssociatedAppointment = lambda add: meet; inbox.append(one); fresh(-1)
    got = said("accept it", act="invite", answer="accept"); check("an invitation is accepted after a yes that names who hears of it, what and when", told == [3] and f"Anna Berger ({ANNA[1]})" in asked[-1] and "Kick-off" in asked[-1] and "from noon to 1 PM" in asked[-1] and "is told" in got, (got, asked[-1], told))
    sent = len(world.sent); got = said("propose Monday at 3 instead", act="invite", answer="propose", when=f"{NOW + dt.timedelta(5):%Y-%m-%d} 15:00"); check("another time is a mail to her, with the new time in it, after a yes", told == [3] and len(world.sent) == sent + 1 and world.sent[-1][0] == [ANNA[1]] and "3 to 4 PM" in world.sent[-1][2] and ANNA[1] in asked[-1], (got, world.sent[-1])); del inbox[-1]
    fresh(1); hint = web.app.outlook.about("who is waiting for me, and answer the most urgent", NOW); check("the model gets who waits, and none of his own mails", "want an answer from him" in hint and "see you then" not in hint, hint[-500:])
    got = web.serve(dict(do="mail", act="waiting"), Fake(app="OUTLOOK.EXE", at=dict(window_id=1))); check("who waits: Anna and the one with the contract", "Anna Berger" in got, got); world.chosen.clear(); world.open = None


def times():
    now = dt.datetime(2026, 12, 30, 10, 0); a, b = now.replace(hour=15), now.replace(hour=16); at = lambda t: says(mailweb.moved, t, a, b, now)
    for said, start, long in (("tomorrow", "2026-12-31 15:00", 60), ("at 4", "2026-12-30 16:00", 60), ("4 pm", "2026-12-30 16:00", 60), ("friday at 11", "2027-01-01 11:00", 60), ("tomorrow at 9:30", "2026-12-31 09:30", 60), ("an hour later", "2026-12-30 16:00", 60) if False else ("one hour later", "2026-12-30 16:00", 60),
                              ("half an hour earlier", "2026-12-30 14:30", 60), ("next week", "2027-01-06 15:00", 60), ("tomorrow from 2 to 4 pm", "2026-12-31 14:00", 120), ("2027-01-05 10:30", "2027-01-05 10:30", 60), ("friday", "2027-01-01 15:00", 60)):
        got = at(said); check(f"moved {said}", not isinstance(got, str) and f"{got[0]:%Y-%m-%d %H:%M}" == start and (got[1] - got[0]).seconds == long * 60, got)
    chips = {"3pm to 4pm, Budget review, Robin Vale, Accepted, Location: Room 4, December 30, 2026": (a, b), "11:30am to 1pm, Lunch, Robin Vale, No location, December 30, 2026": (now.replace(hour=11, minute=30), now.replace(hour=13)), "Budget review, 3:00 PM to 4:00 PM, Wednesday, December 30, 2026, Room 4, By Robin Vale, Busy": (a, b), "Create": None, "Today, Wednesday, December 30": None}
    for label, want in chips.items():
        got = mailweb.entry(label); check(f"calendar page: {label[:40]}", got is None and want is None or got and got[1:] == want and (got[0].startswith(("Budget review", "Lunch"))), got)
    some = [("x", "Stand-up", now.replace(hour=9), now.replace(hour=9, minute=15)), ("y", "Budget review", a, b), ("z", "Budget talk", a + dt.timedelta(1), b + dt.timedelta(1))]
    one = lambda **k: says(mailweb.which, some, k, now)
    check("the 3 o'clock is today's", one(at="3 o'clock")[0] == "y", one(at="3 o'clock")); check("a name that fits two is asked about", "several entries fit" in one(title="budget"), one(title="budget")); check("nothing at that time is not the nearest one", "no such entry" in one(at="4 pm"), one(at="4 pm"))


def said():
    m = mailweb.Mailweb(Fake(terppilot=Fake(window=None), asked=""))
    for text, want in {"send it": "send", "ok send it": "send", "send the reply now": "send", "send it to Tom": None, "send it tomorrow": None, "don't send it": None, "archive this": "archive", "archive all of these": "archive", "archive the newsletters": None, "unsubscribe from this": "unsubscribe", "unsubscribe from Nike": None,
                       "save the attachment to my invoices folder": "files", "put those attachments in the harbor folder": "files", "find the invoice from Lena": "find", "open the last one from Priya": "find", "find the one from him": None, "find the slides from the meeting": None, "show me the last one from the bank": "find", "find the invoice from Lena and pay it": None, "accept it": "invite", "decline the meeting": "invite", "accept the changes": None}.items():
        got = m.sure(text); check(f"said: {text}", (got or {}).get("act") == want, got)
    m.app = Fake(of=lambda w: 1 if w else None, running=lambda: 1)
    for text, want in {"who is still waiting for an answer from me": "waiting", "what needs me today in order": "day", "who hasn't answered me yet": "silent", "if she has not answered by thursday remind me": "remind", "who is waiting at the door": None, "learn how i write": "learn"}.items():
        got = m.quick(text, Fake(app="x")); check(f"at once, without a model: {text}", (got or {}).get("act") == want, got)
    check("the folder is a name, not a sentence", m.sure("save the attachment to my invoices folder")["to"].casefold() == "invoices", m.sure("save the attachment to my invoices folder"))


if __name__ == "__main__":
    for part in (bird, outlook, times, said):
        print("==", part.__name__); part()
    print(f"mailapp: {good} good" + f", {bad} bad" * bool(bad)); sys.exit(bool(bad))
