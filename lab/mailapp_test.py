"""What is read out of Thunderbird's own files, and what comes of it: who is meant, which mail fits, what nobody has answered, and his calendar. On files made here, with invented people.
Also classic Outlook, on a stand-in with the names of its documented object model. Nothing is opened and no mail program is needed.

    python lab/mailapp_test.py
"""
from here import LAB, ROOT, SCRATCH
import datetime as dt, shutil, sqlite3, sys, tempfile
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest import mock
from unittest.mock import patch
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import mailapp, mailstore, mailweb, pilot
from outcome import Outcome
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
    two = mailapp.Bird(Fake(host=Fake(desktop=Fake(front_of=lambda x: opened.append(x["window_id"]))), terppilot=Fake(check=lambda: None))); inbox, own, wanted = dict(window_id=1), dict(window_id=2), Fake(id="7@x.example", subject="Weekly digest", mail=ANNA[1], name=ANNA[0])
    two.tabs = lambda: iter([(inbox, "list"), (own, "alone")]); two.head = lambda tab: (*OTHER, "Lunch?") if tab == "list" else (*ANNA, "Weekly digest")
    two.ask_it = lambda *a: None
    check("a mail that came up in a window of its own is found there", two.show(wanted) == (own, "alone") and opened == [2], opened); opened.clear()
    two.windows, two.root, two.part = lambda: [inbox, own, dict(window_id=3)], lambda x: x["window_id"], lambda root, name: root > 1
    with patch.object(mailapp.native, "u", Fake(GetForegroundWindow=lambda: 9)):         # the bar with the question, or the window for choosing a file
        two.web.terppilot.window = Fake(at=dict(window_id=3)); check("two mails are being written: the one that is worked in", two.writing()[1] == 3)
        two.web.terppilot.window = Fake(at=dict(window_id=1)); got = says(lambda: two.writing()); check("and from the list it is not certain which", got.startswith("NO:") and "several" in got, got)
    with patch.object(mailapp.native, "u", Fake(GetForegroundWindow=lambda: 2)): check("the one in front of him goes first", two.writing()[1] == 2)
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
    one = Fake(id="1", mail="a@x.example", read=False, subject="A"); app.at = lambda step: (None, None, one); app.focus = lambda tab: None; app.mails = lambda mail: [one]; app.until = lambda test, wait: test(); app.stands = lambda tab, mail: None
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
    def Remove(s, n): del s[n - 1]
    def Add(s, who): m = mailstore.sender(who); s.append(Fake(Name=m[0], Address=m[1], AddressEntry=None, Type=1)); return s[-1]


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
    changes = {"a file is added": lambda: world.open.Attachments.append(Fake(FileName="salaries.xlsx")), "another account": lambda: setattr(world.open, "SendUsingAccount", "work@office.example"), "another subject": lambda: setattr(world.open, "Subject", "Fw"), "another text": lambda: setattr(world.open, "Body", "I quit."), "one goes unseen from now on": lambda: setattr(world.open.Recipients[0], "Type", 3)}
    for how, turn in changes.items():
        do(act="reply", text="See you."); yes[0] = lambda what: turn() or True; got = do(act="send"); check(f"{how} while he is asked: it is not sent", len(world.sent) == sent and "changed while I asked" in got, got); yes[0] = True; world.open = None
    do(act="reply", text="See you."); world.open.Recipients.Add("Old Boss <boss@rival.example>"); world.open.Recipients[-1].Type = 3; world.open.SendUsingAccount = "private@home.example"; yes[0] = False; do(act="send"); check("the card names the blind copy as one, and the account", "blind copy to boss@rival.example" in asked[-1] and "from private@home.example" in asked[-1], asked[-1]); yes[0] = True; world.open = None
    got = do(act="write", to="Anna", subject="Contract", text="It is signed."); check("two Annas: nothing is written, he is asked", "there are 2 people called Anna" in got and world.open is None and len(world.sent) == sent, got)
    got = do(act="write", to="Anna Berger", subject="Late", text="Ten minutes late.", send=True); check("a new mail to the right Anna, one yes, sent once", len(world.sent) == sent + 1 and world.sent[-1][:2] == ([ANNA[1]], "Late"), (got, world.sent[-1]))
    world.chosen[:] = [inbox[2]]; got = do(act="files", to="Invoices"); got = do(act="files", to="Invoices"); check("files go into the folder he names, and nothing is written over", sorted(p.name for p in (folder / "Invoices").iterdir()) == ["Invoice 2026-118 (2).pdf", "Invoice 2026-118.pdf"], got)
    n = len(asked); do(act="archive"); check("the chosen mail is archived without a question", world.moved == [("Invoice 2026-118", "Archive")] and len(asked) == n, world.moved)
    move = lambda **k: says(web.serve, dict(k, do="event", act="move"), w); sent = len(world.sent)
    got = move(at="3 o'clock", when="tomorrow", tell=True); check("the 3 o'clock goes to tomorrow, those invited are told, and the question says it all", meet.Start == at + dt.timedelta(1) and meet.End == at + dt.timedelta(days=1, hours=1) and world.sent[-1] == "meet" and all(x in asked[-1] for x in ("Budget review", "Sofia Marsh, Tom Reed", "from 3 to 4 PM")) and "Room 4" not in asked[-1], (got, asked[-1]))
    got = move(title="Planning", when="tomorrow at 9", day="tomorrow"); check("a meeting that somebody else called is left alone", "only they can move it" in got and len(world.sent) == sent + 1, got)
    mailapp.undo.note = mailweb.undo.note = real; shutil.rmtree(folder, ignore_errors=True)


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
    for text, want in {"send it": "send", "ok send it": "send", "send the reply now": "send", "send it to Tom": None, "send it tomorrow": None, "don't send it": None, "archive this": "archive", "archive all of these": "archive", "archive the newsletters": None, "unsubscribe from this": None, "unsubscribe from Nike": None,
                       "save the attachment to my invoices folder": "files", "put those attachments in the harbor folder": "files", "find the invoice from Lena": "find", "open the last one from Priya": "find", "find the one from him": None, "find the slides from the meeting": None, "show me the last one from the bank": "find", "find the invoice from Lena and pay it": None}.items():
        got = m.sure(text); check(f"said: {text}", (got or {}).get("act") == want, got)
    check("the folder is a name, not a sentence", m.sure("save the attachment to my invoices folder")["to"].casefold() == "invoices", m.sure("save the attachment to my invoices folder"))


def orders():
    """A shortcut must not send the draft and call the whole request done."""
    import host, injection_test as rig
    from horizon_script import Script
    window = rig.Native(title="Write: Design meeting - Thunderbird", app="thunderbird.exe", url="")
    desktop = Fake(describe=lambda _: "", current=lambda: window, known=lambda _: window, windows=list, rolling=lambda: False)
    event = "add dentist to my calendar for tomorrow at 3"
    singles = {"send this mail": "send", "send it": "send", "archive this": "archive", "archive all of these": "archive",
               "mark it unread": "unread", "save the attachment to invoices": "files", "find the invoice from Lena": "find", event: "event"}
    pairs = [
        ("send this mail", " and ", "set a timer for 10 minutes"),
        ("send this mail", " and ", "open Chrome"),
        ("archive this", " and ", "the next one"),
        ("save the attachment", " and ", "send it"),
        ("mark it unread", " then ", "close this window"),
        ("archive this", " then ", "set a timer for five minutes"),
        ("find the invoice from Lena", ", ", "open Chrome"),
        ("save the attachment to invoices", ", ", "send it"),
        ("send it", ". ", "Open Chrome"),
        ("archive this", ". ", "Mark it unread"),
        ("send this mail", ", uh, and then ", "set a timer for ten minutes"),
        (event, " and ", "open Chrome"),
    ]

    def run(goal, want=None):
        brain = Script(lambda _: [dict(do="ask", say="Which one first?")])
        p = pilot.TerpPilot(rig.Driver(window), brain, lambda *a, **k: False)
        h = p.host = host.Host(Fake(terppilot=p, desktop=desktop, hands=p.hands, data=SCRATCH, state="live", push=lambda **k: None, log=lambda *a, **k: None))
        web = h.addons["mailweb"] = mailweb.Mailweb(h)
        web.app.bird.there = lambda: True
        web.fits = lambda goal: ""
        acts = []
        def serve(step, window):
            acts.append(step.get("act", step["do"]))
            p.told.append("Read back the change")
            return Outcome("done", "Read back the change", "read back")
        p.serve = serve
        p.later = lambda hit, page, desktop, end, *a: acts.append(hit.kind) or end("done", hit.name, quick=True)
        window.did.clear()
        result = p.run(goal, window, desktop=desktop)
        ok = (acts == [want] and not brain.prompts and result["status"] == "done" if want
              else not acts and brain.prompts and goal in brain.prompts[0])
        check(f"{want or 'whole order to planner'}: {goal}", bool(ok) and not window.did, (acts, window.did, result))

    class Noon(dt.datetime):            # from midnight to four "tomorrow" can be either day, and then he is asked: see when.meant
        @classmethod
        def now(cls, tz=None):
            return dt.datetime(2026, 12, 30, 12)
    clock = Fake(**{**vars(dt), "datetime": Noon})
    with mock.patch.object(mailapp, "dt", clock), mock.patch.object(mailweb, "dt", clock):
        for goal, want in singles.items():
            run(goal, want)
        for left, join, right in pairs:
            run(left + join + right)
            run(right + join + left)

    # This time let the planner act. Only the program behind the service is
    # a stand-in: its receipt must not stand for the rest of the request.
    import teamchat
    done, send, timer = dict(do="done"), dict(do="mail", act="send"), dict(do="timer", minutes=10)
    chat = dict(do="chat", act="send", to="Ana", text="Ready")
    def plan(goal, first, again, want, status, left="", *, browser=False):
        replies = iter([first, again])
        brain = Script(lambda _: next(replies, [dict(do="fail", say="Unexpected turn")]))
        p = pilot.TerpPilot(rig.Driver(window), brain, lambda *a, **k: False)
        h = p.host = host.Host(Fake(terppilot=p, desktop=desktop, hands=p.hands, data=SCRATCH, state="live", push=lambda **k: None, log=lambda *a, **k: None))
        web = h.addons["mailweb"] = mailweb.Mailweb(h)
        h.addons["teamchat"] = teamchat.Teamchat(h)
        web.fits = h.addons["teamchat"].fits = lambda goal: ""
        web.quick = h.addons["teamchat"].quick = lambda *a: None
        acts = []
        def receipt(step, *_):
            acts.append(step.get("act", step["do"]))
            p.told.append("Sent." if step.get("act") == "send" else "Read back the change.")
            p.report = p.told[-1]
        if not browser:
            web.app.bird.there = lambda: True
            web.app.bird.serve = web.app.bird.move = receipt
        def serve(step, page):
            (web.serve if not browser and step["do"] in ("mail", "event") else receipt)(step, page)
            p.steps.append(dict(step, ms=1))
            p.served += 1
            return Outcome("done", p.report, "read back")
        p.serve = serve
        window.did.clear()
        result = p.run(goal, window, desktop=desktop)
        ok = (acts == want and result["status"] == status and not window.did and len(brain.prompts) == 1 + bool(again)
              and (not left or left in brain.prompts[-1]) and (status != "unverified" or left in result["say"]))
        check(f"{status} after {want}: {goal}", ok, (acts, result, brain.prompts[-1][:280] if brain.prompts else ""))

    plan("send it. Open Chrome", [send, done], [done], ["send"], "unverified", "Open Chrome")
    plan("send it. Open Chrome", [send, done], [send, done], ["send"], "unverified", "Open Chrome")
    plan("send it. Open Chrome", [send, done], [dict(do="key", key="Ctrl+Enter"), done], ["send"], "unverified", "Open Chrome")
    plan("send it. Open Chrome", [send, done], [dict(do="look")], ["send"], "unverified", "Open Chrome")
    plan("send it. Open Chrome", [send, done], [dict(do="mail", act="write", send=True), done], ["send"], "unverified", "Open Chrome")
    plan("send it and set a timer for 10 minutes", [send, done], [timer, done], ["send", "timer"], "done", "set a timer")
    plan("set a timer for 10 minutes and send it", [timer, send, done], None, ["timer", "send"], "done")
    plan("send it and set a timer for 10 minutes", [send, timer, done], None, ["send", "timer"], "done")
    plan("archive this. Mark it unread", [dict(do="mail", act="archive"), done], [dict(do="mail", act="unread"), done], ["archive", "unread"], "done", "Mark it unread")
    plan("move lunch to tomorrow then open Chrome", [dict(do="event", act="move", title="lunch", when="tomorrow"), done], [done], ["move"], "unverified", "open Chrome")
    plan("tell Ana Ready then open Chrome", [chat, done], [chat, done], ["send"], "unverified", "open Chrome")
    plan("tell Ana Ready then open Chrome", [chat, done], [dict(chat, act="reply"), done], ["send"], "unverified", "open Chrome")
    plan("save the attachment to invoices, send it", [dict(do="mail", act="files", to="invoices"), done], [send, done], ["files", "send"], "done", "send it")
    plan("tell Ana Ready then set a timer for 10 minutes", [chat, done], [timer, done], ["send", "timer"], "done", "set a timer")
    plan('tell Ana "Ready then open Chrome"', [dict(chat, text="Ready then open Chrome"), done], None, ["send"], "done")
    plan("send this mail", [send, done], None, ["send"], "done")
    plan("send it. Open Chrome", [send, done], None, ["send"], "done", browser=True)


def one_box(box, given=True):
    """Thunderbird before him: `lies` is the mail that stands there, box what the index holds. What is pressed goes to whatever stands there then."""
    import door
    at = Fake(lies=[box[0]], title="Inbox - robin@vale.example - Mozilla Thunderbird", window=7); done, asked = [], []
    me = Fake(check=lambda: None, waited=0, emit=lambda *a, **k: None)
    host = Fake(terppilot=me, desktop=Fake(windows=lambda: [], shy=lambda h: False, front_of=lambda x: None))
    web = Fake(host=host, terppilot=me, senders=lambda s: [s["from"]] if s.get("from") else [], of=lambda s: (s.get("from", ""), ""), says=lambda t: t, ask=lambda what, item="", lines=(): (asked.append((what, list(lines))), at.then(at)))
    b = mailapp.Bird(web); b.files_ = Fake(there=lambda: True, mails=lambda who="": [m for m in box if not who or who in (m.mail, m.name)], people=lambda: [])
    b.main = lambda: (dict(window_id=at.window, title=at.title), "tab"); b.part = lambda root, id: Fake(id=id, CurrentName=""); b.seen = lambda e: e.id != "attachmentName"; b.focus = lambda tab: None; b.tabs = lambda: iter([b.main()])
    line = lambda m: f"{m.name} <{m.mail}>, {m.subject}, {m.at:%H:%M}"
    b.rows = lambda tab: [mailapp.re.match(r"(.*?)(?: <(.+?)>)?, (.*)", line(m)) for m in at.lies] if len(at.lies) > 1 else []
    b.head = lambda tab: (at.lies[0].name, at.lies[0].mail, at.lies[0].subject, f"{at.lies[0].at:%H:%M}") if len(at.lies) == 1 else None
    b.count = lambda tab: 0; b.text_of = lambda e: ""; b.parts = lambda *a: []
    def ask_it(link): at.lies = [next(m for m in box if mailapp.quote(m.id, safe="@$.+-_=!*") in link)]
    b.ask_it = ask_it
    def push(e): done.append([m.id for m in at.lies]); at.lies = [LAST]
    b.push = push
    def go(act, then=lambda at: None, lies=None, **k):
        at.lies, at.then, at.title, at.window = list(lies or [box[0]]), then, "Inbox - robin@vale.example - Mozilla Thunderbird", 7; done.clear(); asked.clear()
        step = door.Given(do="mail", act=act, **k); step.doubt = given
        return says(getattr(b, act), step), [x for some in done for x in some], list(asked)
    return go


def letter(id, name="Shop News", mail="news@shop.example", subject="Weekly deals", hour=9, text="", where="imap://robin@mail.example/INBOX", minute=0):
    return mailstore.Mail(id, name, mail, "robin@vale.example", subject, NOW.replace(hour=hour, minute=minute), True, False, "Inbox", [], text or f"text of {id}", False, id, where)


LAST = letter("last", "Nobody", "nobody@x.example", "What comes next")


def same():
    """The yes is for the mails on the card. Whatever he does in Thunderbird while it is open: those go, or none."""
    real, mailapp.undo.note = mailapp.undo.note, lambda *a, **k: None; front = mailapp.native.u; mailapp.native.u = Fake(GetForegroundWindow=lambda: 7)
    A, B, C, D = letter("a@x"), letter("b@x", "Ada", "ada@work.example", "Contract 7, signed"), letter("c@x", hour=8), letter("d@x", minute=5)          # C and D: the same shop with the same subject
    def lie(*some): return lambda at: setattr(at, "lies", list(some))
    def turn(**k): return lambda at: at.__dict__.update(k)
    while_asked = {"another mail": lie(B), "the same subject an hour before": lie(C), "the same subject five minutes later": lie(D), "one more is chosen": lie(A, B), "another folder shows": turn(title="Archive - robin@vale.example - Mozilla Thunderbird"),
                   "another account shows": turn(title="Inbox - work@vale.example - Mozilla Thunderbird"), "another window": turn(window=9), "a mail that the index does not know": lie(letter("z@x", "Eve", "eve@x.example", "New")), "no mail": lie(LAST)}
    for act in ("delete", "archive"):
        go = one_box([A, B, C, D, LAST])
        got, gone, asked = go(act); check(f"{act}: the open mail goes after its card", gone == ["a@x"] and len(asked) == 1 and "Weekly deals" in asked[0][1][0], (got, gone, asked))
        for how, then in while_asked.items():
            got, gone, asked = go(act, then); check(f"{act}, while the card is open: {how}: nothing goes, and he hears it", not gone and got.startswith("NO: ") and asked, (got, gone))
        got, gone, _ = go(act, lies=[A, B], many=True); check(f"{act}: two chosen ones go", gone == ["a@x", "b@x"], (got, gone))
        got, gone, _ = go(act, lie(B, D), lies=[A, B], many=True); check(f"{act}: two others chosen: nothing goes", not gone and got.startswith("NO: "), (got, gone))
        got, gone, _ = go(act, **{"from": "Ada"}); check(f"{act} by name: that mail is opened and goes", gone == ["b@x"], (got, gone))
        twin = one_box([A, letter("a@x", where="imap://robin@other.example/INBOX"), LAST]); got, gone, _ = twin(act); check(f"{act}: one mail in two accounts is left alone", not gone and "two of his accounts" in got, (got, gone))
        twice = one_box([A, letter("a@x", where="imap://robin@mail.example/All"), LAST]); got, gone, _ = twice(act); check(f"{act}: one mail in two folders of one account goes", gone == ["a@x"], (got, gone))
        odd = one_box([letter("", text="x"), LAST]); got, gone, _ = odd(act); check(f"{act}: one without a number is left alone", not gone and got.startswith("NO: "), (got, gone))
    go = one_box([A, B, C, D, LAST], given=False); got, gone, asked = go("archive"); check("archive at his own word: no card, and it goes", gone == ["a@x"] and not asked, (got, gone, asked))
    b = mailapp.Bird(Fake(host=Fake(), terppilot=Fake(check=lambda: None))); pressed = []; b.key = lambda *a: pressed.append(a); b.writing = lambda: pressed.append("window"); got = says(b.serve, dict(do="mail", act="redo", text="Thursday works!"), None)
    check("Thunderbird: another text for a draft is refused before any key, and the planner is not offered that step", "nothing was changed" in got and not pressed and '"act":"redo"' not in mailapp.steps(b) and '"act":"send"' in mailapp.steps(b) and '"act":"redo"' in mailapp.steps(mailapp.Classic), (got, pressed))
    b = mailapp.Bird(Fake(host=Fake(), terppilot=Fake())); got = says(b.serve, dict(do="mail", act="unsubscribe"), None); check("Thunderbird has no step to unsubscribe", got.startswith("NO: a mail step has act"), got)
    mailapp.undo.note, mailapp.native.u = real, front


def pages():
    """On a page of his mail or his calendar everything is done by the page side of mailweb.py. No step that came with the programs reaches a page."""
    real = mailweb.page.address
    for url in ("https://mail.google.com/mail/u/0/#inbox/x", "https://outlook.live.com/mail/0/inbox", "https://calendar.google.com/calendar/u/0/r/week"):
        mailweb.page.address = lambda hwnd: url
        try:
            def touched(*a, **k): raise Trouble("this was for the page")
            w = Fake(tap=1, app="chrome.exe", url=url, title="x", body=[], at=dict(window_id=1), click=touched, key=touched, set=touched, type=touched, chord=touched, visit=touched, find=lambda *a: None, doc=None); w.read = w.steady = lambda: w
            host = Fake(terppilot=Fake(check=lambda: None, window=w, report="", goal="", guest=None), asked="", order="", said="", addons={}, approve=touched, system=Fake(files=Fake(where=lambda n: [SCRATCH], places=dict(downloads=[SCRATCH]))), desktop=Fake(windows=lambda: [dict(app_name="thunderbird.exe", window_id=9)], shy=lambda h: False))
            m = mailweb.Mailweb(host); program = Fake(EXE={"thunderbird.exe"}, there=lambda: True, private=lambda: False, serve=lambda *a: "PROGRAM", move=lambda *a: "PROGRAM", send=lambda *a: "PROGRAM", reply=lambda *a: "PROGRAM", draft_now=lambda: None)
            m.app.bird, m.app.outlook = program, Fake(EXE={"outlook.exe"}, there=lambda: False)
            for act in ("send", "write", "forward", "redo", "archive", "files", "unread"):
                got = says(m.serve, dict(do="mail", act=act, to="Ada", text="Hello"), w); check(f"{url[8:22]}: {act} is for the page alone and reaches no program", "PROGRAM" not in str(got) and str(got).startswith("NO: "), got)
            m.terppilot.goal = "Move the budget meeting to 5"
            with patch("dayplan.serve", touched): got = says(m.serve, dict(do="event", act="move", title="Budget", when="at 5"), w)
            check(f"{url[8:22]}: no entry is moved in a program, and none is made of that", "PROGRAM" not in str(got) and str(got).startswith("NO: "), got); m.terppilot.goal = ""
            check(f"{url[8:22]}: the planner hears nothing of a program", "Thunderbird" not in m.fits("Move the budget meeting to 5 and send it to Tom"), m.fits("Move the budget meeting to 5 and send it to Tom"))
            for said in ("send it", "archive this", "save the attachments to invoices", "mark this unread"):
                step = m.quick(said, w); got = says(m.serve, dict(step), w) if step else "NO: "; check(f"{url[8:22]}: {said!r} is for the page or the brain, never for a program", "PROGRAM" not in str(got) and str(got).startswith("NO: "), (step, got))
        finally: mailweb.page.address = real
    for app, tap in (("chrome.exe", 1), ("firefox.exe", None)):
        mailweb.page.address = lambda hwnd: ""
        try: w = Fake(app=app, url="", title="Inbox - me@x.example - Gmail", body=[], at=dict(window_id=1), **(dict(tap=1) if tap else {})); w.read = lambda: w; m.terppilot.window = w; got = says(m.serve, dict(do="mail", act="reply", text="Yes"), w); check(f"{app} does not say where it is: no program behind it takes the answer", "PROGRAM" not in str(got), got)
        finally: mailweb.page.address = real
    bird = Fake(EXE={"thunderbird.exe"}, there=lambda: True); classic = Fake(EXE={"outlook.exe"}, there=lambda: True)
    def meant(said, url="", app="notepad.exe", open_=("thunderbird.exe", "outlook.exe")):
        """Which program a step with these words is for, with that in front."""
        w = Fake(app=app, url=url, at=dict(window_id=2), **(dict(tap=1) if url or app == "chrome.exe" else {})); web = mailweb.Mailweb(Fake(terppilot=Fake(goal=said, spoken=said, window=w), desktop=Fake(windows=lambda: [dict(app_name=x) for x in open_])))
        web.app.bird, web.app.outlook = bird, classic; got = web.app.of(w); return "bird" if got is bird else "outlook" if got is classic else got
    gmail, live = "https://mail.google.com/mail/u/0/#inbox", "https://outlook.live.com/mail/0/inbox"
    for said, where, want in (("reply that Friday works", dict(url=gmail), None), ("reply that Friday works", dict(app="chrome.exe"), None), ("reply that Friday works", dict(url="https://example.com/a"), None), ("reply that Friday works", {}, None), ("what needs an answer today", dict(app="explorer.exe"), None),
                              ("reply that Friday works", dict(app="thunderbird.exe"), "bird"), ("archive this", dict(app="OUTLOOK.EXE"), "outlook"), ("reply that I cannot open Thunderbird", dict(url=gmail), None), ('reply with "I cannot open Thunderbird"', dict(app="chrome.exe"), None), ("write to Ada in my Outlook", {}, None), ("write to Ada in Outlook", dict(url=live), None),
                              ("write to Ada in Outlook on the web", {}, None), ("what is the outlook for tomorrow", {}, None), ("find Lena's invoice in Thunderbird", dict(open_=("outlook.exe",)), None)):
        check(f"{said!r} with {where or 'Notepad'} in front: {want or 'no mail program'}", meant(said, **where) == want, meant(said, **where))


def hints():
    """What of his mail goes to the brain with a request."""
    theirs, mine = letter("t@x", "Dr Weber", "doc@clinic.example", "Your test result", text="The biopsy is positive"), letter("m@x", "Robin Vale", "robin@vale.example", "Results", text="I have had this pain since May")._replace(mine=True)
    def ask(goal, front, private=False, open_=theirs):
        window = Fake(app="thunderbird.exe" if front else "notepad.exe", at=dict(window_id=9 if front else 5, pid=2), url="", title="x")
        me = Fake(goal=goal, check=lambda: None, window=window, guest=None); host = Fake(terppilot=me, said=goal, desktop=Fake(windows=lambda: [dict(app_name="thunderbird.exe", window_id=9, pid=2, title="Inbox")], shy=lambda h: private), addons={})
        w = mailweb.Mailweb(host); b = w.app.bird; b.files_ = Fake(there=lambda: True, mails=lambda who="": [theirs, mine], people=lambda: [mailstore.Person("Dr Weber", "doc@clinic.example")]); b.open_mail = lambda: open_; b.draft_now = lambda: None; b.calendar_shows = lambda: False
        return w.fits(goal)
    none = ["Tell me a joke", "Let me hear some jazz", "Write a haiku about snow", "Answer in French: what is a boiler?", "Make the title bold", "How do I let water out of the boiler?", "Send the coin to the left", "What's the weather?", "What time is it?", "Is it raining?", "What's new in Python 3.14?", "Why is sleep important?", "What is the most important river in Africa?",
            "Let the timer run for ten minutes", "Write a poem that rhymes", "Attach the camera to the player", "What's the outlook for tomorrow?", "Play some music", "Draft a plan for a birthday party", "Forward the video ten seconds", "Tell me the time in Tokyo", "How does it work when water freezes?", "Send the elf north"]
    for goal in none:
        for front in (False, True):
            got = ask(goal, front); check(f"{'his mail in front' if front else 'his mail behind'}: {goal}", "biopsy" not in got and "since May" not in got and "Weber" not in got, got[-300:])
    for goal in none[:4] + ["Tell Weber I will be late", "What needs an answer today?"]:
        check(f"behind, nothing out of it: {goal}", "biopsy" not in ask(goal, False), goal)
    check("a request about nothing of the kind has not even the steps", not ask("Tell me a joke", False) and not ask("Send the coin to the left", False))
    for goal in ("Tell Weber I will be late", "What needs an answer in my mail?", "What's new in my inbox?", "What needs an answer in Thunderbird?"): check(f"behind: not even the steps: {goal}", not ask(goal, False), ask(goal, False)[-300:])
    for goal, front in (("Reply that Thursday works", True), ("What does this mean?", True), ("Tell him I will be there", True), ("Sum this up", True), ("What needs an answer today?", True), ("What did the email from Weber say?", True), ("Shorter", True), ("Anything urgent?", True), ("What does he want?", True), ("Forward this to Tom", True), ("What's new in my inbox?", True)):
        got = ask(goal, front); check(f"what he points at is there{'' if front else ', his mail behind'}: {goal}", "biopsy" in got and "since May" not in got, got[-300:])
        got = ask(goal, front, private=True); check(f"kept private, only the steps: {goal}", "biopsy" not in got and '"do":"mail"' in got, got[-300:])
    for goal in ("Who is still waiting for an answer from me?", "Who has not answered me yet?"): got = ask(goal, True, private=True); check(f"kept private, nothing counted out of it either: {goal}", "Counted from his mail" not in got and "biopsy" not in got and "since May" not in got, got[-300:])
    check("what he wrote himself is never in it", not any("since May" in ask(g, True, open_=mine) for g in ("Forward this to Tom", "Shorter", "What does this say?", "Read my mail")))


if __name__ == "__main__":
    for part in (bird, outlook, times, said, same, pages, hints, orders):
        print("==", part.__name__); part()
    print(f"mailapp: {good} good" + f", {bad} bad" * bool(bad)); sys.exit(bool(bad))
