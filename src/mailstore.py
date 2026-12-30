"""What lies in the mail program on this PC: Thunderbird's own index of his mails, and its calendars. Read only, only when he asks for his mail, and nothing of it is kept.

Thunderbird holds these files open for itself. They are read beside it: a small one with what it has not put in order yet (the -wal file), a large one as it lies there.
What a mail says is other people's text. What to do with it stands in mailapp.py.
"""
import configparser
import datetime as dt
import difflib
import json
import os
import re
import sqlite3
import struct
import time
from collections import namedtuple
from email import message_from_bytes, policy
from email.utils import parsedate_to_datetime
from pathlib import Path

import undo
import words
from pc import Trouble

Mail = namedtuple("Mail", "id name mail to subject at read answered folder files text mine talk")
Person = namedtuple("Person", "name mail")
MOST, BIG, PATIENCE = 4000, 200 * 2 ** 20, 2.5       # mails that are looked through for words; bytes of a file that is put together in memory; seconds for one look
OUT = re.compile(r"(?i)(?:^|[/.])(?:trash|deleted(?: items| messages)?|bin|junk|spam|bulk mail|drafts?|templates|outbox|unsent messages|papierkorb|gelöscht\w*|entwürfe|papelera|borradores|corbeille|brouillons|cestino|bozze|lixeira|rascunhos|kosz|prullenbak)$")
MACHINE = re.compile(r"(?i)^(?:[\w.+-]*(?:no|not|do.?not)[._-]?reply[\w.+-]*|(?:[\w+-]+\.)*(?:news\w*|newsletters?|notifications?|updates?|offers?|deals|marketing|mailer[\w-]*|bounces?|alerts?|receipts?|billing|promo\w*|digest)(?:[.+-][\w.+-]*)?)@")
SAME = dict(bill=("invoice", "bill"), bills=("invoice", "bill"), invoice=("invoice", "bill"), invoices=("invoice", "bill"))
MANNER = ('A mail is written the way he writes: short, his words, his language, the greeting that the other one uses, his name under it if he signs so. Say only what he said: no promise, time or reason of your own. '
          'Two people with one name: the step asks which one, never choose for him. Everybody in a mail is answered only if he says all. Shorter, warmer and the like are about the draft as it stands now: do it at once. A question of his about his mail is answered with {{"do":"answer","say":"..."}}.\n')
MORE = ('Somebody more in it: "cc":["Tom Reed"] in reply, write or forward ("bcc" if hidden); somebody less: "without":["Priya"]. "Loop in Tom", "copy Tom": that is a reply with cc, never a forward. {{"do":"mail","act":"copy","to":"Tom Reed"}} puts him into the draft that is open, "without":"Priya" there takes her out\n'
        'With a file: "attach":[{{"from":"Lena","words":"invoice"}}] takes what hangs on another mail, "attach":["budget.xlsx"] a file on his PC; {{"do":"mail","act":"attach","from":"Lena","words":"invoice"}} for the draft that is open\n'
        '{{"do":"mail","act":"invite","answer":"accept"}} answers the open invitation, or that of "from": accept, decline, maybe; "answer":"propose","when":"Thursday at 3 pm" asks for another time\n'
        '{{"do":"mail","act":"remind","from":"Lena","when":"Thursday"}} reminds him if this one has not answered by then; without from it is whoever the last mail went to. Never a timer for that\n'
        '{{"do":"mail","act":"waiting"}} says everybody who waits for his answer, "day" all that needs him today in order, "silent" who has not answered him. They speak for themselves\n')
PEOPLE = re.compile(r"([^<>()@;,]{0,60}?) ?[(<]?([\w.+'-]+@[\w-]+(?:\.[\w-]+)+)[)>]?")
plain = lambda text: " ".join(words.clean(str(text or "")))

together = lambda names: (lambda x: ", ".join(x[:-1]) + " and " * (len(x) > 1) + x[-1] if x else "")(list(dict.fromkeys(names)))          # every one of them, also of five
everybody = lambda who: together([n if n == m or sum(plain(n) == plain(x) for x, _ in who) < 2 else f"{n} ({m})" for n, m in who])


def sender(author):
    """(name, address). Behind them the index writes the name from the address book, or "undefined"."""
    m = re.match(r'\s*"?(.*?)"?\s*<([^<>\s]+@[^<>\s]+)>', str(author or ""))
    alone = re.search(r"[^<>\s]+@[^<>\s]+", str(author or ""))
    return (words.shown(m[1]).strip(), m[2]) if m else ("", alone[0] if alone else "")


def merged(path):
    """The database with what stands in its -wal file, in memory. The pages of a change count once the change is complete, and only those of the newest round."""
    data, log = bytearray(Path(path).read_bytes()), Path(path + "-wal").read_bytes()
    size, one, two = struct.unpack(">I4xII", log[8:24])
    at, new, last = 32, {}, 0
    while size and at + 24 + size <= len(log):
        page, whole, a, b = struct.unpack(">IIII", log[at:at + 16])
        if (a, b) != (one, two):
            break
        new[page] = at + 24
        if whole:
            for n, start in new.items():
                end = n * size
                data.extend(bytes(max(0, end - len(data))))
                data[end - size:end] = log[start:start + size]
            new, last = {}, whole
        at += 24 + size
    if last:
        del data[last * size:]
    data[18:20] = b"\1\1"                    # it needs no -wal file any more
    db = sqlite3.connect(":memory:")
    db.deserialize(bytes(data))
    return db


def view(path):
    """That database, to be read and never to be changed, though its program has it open."""
    path = str(path)
    try:
        if os.path.getsize(path + "-wal") > 32 and os.path.getsize(path) < BIG:
            return merged(path)
    except OSError:
        pass
    return sqlite3.connect(Path(path).as_uri() + "?mode=ro&immutable=1", uri=True)


def profile():
    """The folder of the profile that Thunderbird opens by itself, or None."""
    home = Path(os.environ.get("APPDATA", "")) / "Thunderbird"
    ini = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        ini.read(home / "profiles.ini", encoding="utf-8-sig")
    except (OSError, configparser.Error, UnicodeDecodeError):
        return None
    main = next((ini[s]["Default"] for s in ini.sections() if s.startswith("Install") and ini[s].get("Default")), "")
    some = [(ini[s].get("Path", ""), ini[s].get("Default") == "1") for s in ini.sections() if s.startswith("Profile")]
    path = main or next((p for p, first in some if first), "") or (some[0][0] if some else "")
    path = Path(path) if os.path.isabs(path) else home / path if path else None
    return path if path and path.is_dir() else None


def fits(name, person):
    """Is every word of the name he said one of this person's names? "Anna Berger" is not Anna Bergmann."""
    if "@" in name:
        return name.strip(" <>").casefold() == person.mail.casefold()
    want = words.clean(name)
    have = set(words.clean(person.name)) | set(re.split(r"[^\w]+", person.mail.partition("@")[0].casefold()))
    return bool(want) and all(w in have for w in want)


def the_one(name, people):
    """The one person he means, or it says why that is not clear. Nobody is ever guessed."""
    if (m := re.fullmatch(r"\s*<?([^\s<>@]+@[^\s<>@]+\.[^\s<>@]+)>?\s*", name)):
        return next((p for p in people if p.mail.casefold() == m[1].casefold()), Person("", m[1]))
    got = {p.mail.casefold(): p for p in reversed(people) if fits(name, p)}
    if len(got) == 1:
        return next(iter(got.values()))
    if got:
        raise Trouble(f"there are {len(got)} people called {name}: " + ", ".join(f"{p.name or p.mail} ({p.mail})" for p in list(got.values())[:5]) + ". Ask him which one")
    near = [p for p in people if difflib.SequenceMatcher(None, plain(p.name), plain(name)).ratio() > .75][:3]
    raise Trouble(f"there is no {name} in his mail" + (": ask whether he means " + " or ".join(dict.fromkeys(f"{p.name} ({p.mail})" for p in near)) if near else ". Ask him for the address"))


def sure_of(person, people, said):
    """Two people have a name he said, and the brain took one of them: then he is asked, unless he said what tells them apart, as an address or as the other name."""
    said, has = set(words.clean(said)), set(words.clean(person.name))
    if not (named := has & said):
        return
    others = [p for p in people if p.mail.casefold() != person.mail.casefold() and named <= set(words.clean(p.name))]
    if others:
        raise Trouble(f"he said {' '.join(w.capitalize() for w in words.clean(person.name) if w in named)}, and that can be " + " or ".join(f"{p.name} ({p.mail})" for p in [person, *others[:3]]) + ". Ask him which one")


def search_day(when):
    """A date restriction is never silently dropped."""
    text = str(when or "").strip().casefold()
    if not text:
        return None
    if text in ("today", "yesterday"):
        return dt.date.today() - dt.timedelta(days=int(text == "yesterday"))
    try:
        return dt.date.fromisoformat(text)
    except ValueError:
        raise Trouble("For the mail date say today, yesterday or a date like 2026-01-17.")


def best(mails, who, about):
    """Those that fit best: first the ones that say his words in the subject or the name of a file, then the ones that say them only in the text. The newest first."""
    want = [w for w in words.clean(about) if w not in ("the", "a", "an", "my", "about", "from", "email", "mail", "message", "one")]
    out = {}
    for m in mails:
        if who and not fits(who, Person(m.name, m.mail)):
            continue
        head, body, low = f" {plain(m.subject)} {plain(' '.join(m.files))} ", None, False
        for w in want:
            some = SAME.get(w, (w, w[:-1]) if len(w) > 4 and w.endswith("s") else (w,))
            if any(f" {x}" in head for x in some):
                continue
            body = body if body is not None else f" {plain(m.text)} {plain(m.name)} "
            if not any(f" {x}" in body for x in some):
                break
            low = True
        else:
            out.setdefault(low, []).append(m)
    return sorted(out.get(False) or out.get(True) or [], key=lambda m: m.at, reverse=True)


def unanswered(mails, now, days=10):
    """Mails of people to him that nobody has answered: neither marked so, nor is there a later one of his own in the same talk. Whether they want an answer at all, the brain reads."""
    mine = {}
    for m in mails:
        if m.mine:
            mine[m.talk] = max(m.at, mine.get(m.talk, m.at))
    out = [m for m in mails if not m.mine and not m.answered and now - m.at < dt.timedelta(days=days) and not MACHINE.match(m.mail) and not (m.talk in mine and mine[m.talk] > m.at)]
    seen = set()
    return [m for m in sorted(out, key=lambda m: m.at, reverse=True) if not (m.talk in seen or seen.add(m.talk))]


def shown(m, now, most=350):
    """One mail for the brain: other people's text, in one line."""
    day = "today" if m.at.date() == now.date() else "yesterday" if m.at.date() == now.date() - dt.timedelta(1) else f"{m.at:%A} {m.at:%B} {m.at.day}"
    text = " ".join(words.shown(m.text).split())
    return (f"{words.shown(m.name) or m.mail} <{m.mail}>, {day} {m.at:%H:%M}{'' if m.read else ', unread'}, \"{words.shown(m.subject)}\"" + (f", files: {', '.join(map(words.shown, m.files))}" if m.files else "") +
            (f": {text[:most]}{'...' * (len(text) > most)}" if most else ""))


class Thunderbird:
    """His mails and calendars, as Thunderbird has them on this PC."""

    def __init__(self, home=None):
        self.home = Path(home) if home else profile()

    def there(self):
        return bool(self.home) and (self.home / "global-messages-db.sqlite").is_file()

    def me(self):
        """His own addresses."""
        try:
            prefs = (self.home / "prefs.js").read_text(encoding="utf-8", errors="replace")
        except OSError:
            return set()
        return {x.casefold() for x in re.findall(r'user_pref\("mail\.identity\.id\d+\.useremail", "([^"]+)"\)', prefs)}

    def pref(self, name):
        try:
            prefs = (self.home / "prefs.js").read_text(encoding="utf-8", errors="replace")
        except (OSError, TypeError):
            return ""
        m = re.search(rf'user_pref\("mail\.identity\.id\d+\.{name}", (.+)\);', prefs)
        try:
            return json.loads(m[1]) if m else ""
        except ValueError:
            return ""

    def name(self):
        """His own name, as his mails carry it."""
        return str(self.pref("fullName") or "")

    def signature(self):
        """The signature that Thunderbird puts under his mails by itself, as text."""
        text = str(self.pref("htmlSigText") or "")
        if self.pref("attach_signature") is True:
            try:
                text = (self.home / str(self.pref("sig_file")).replace("[ProfD]", "")).read_text("utf-8", errors="replace")
            except OSError:
                pass
        return re.sub(r"<[^>]+>", " ", text).strip()

    def ask(self, job):
        """What job() reads out of the index. It can be caught in the middle of a change, so it is read again once."""
        for last in (False, True):
            try:
                db = view(self.home / "global-messages-db.sqlite")
                try:
                    return job(db)
                finally:
                    db.close()
            except (sqlite3.DatabaseError, OSError) as e:
                if last:
                    raise Trouble("Thunderbird's index of his mails cannot be read just now") from e
                time.sleep(.15)

    def rows(self, db, who="", newest=MOST, *, day=None, term=""):
        """The newest mails, or those whose sender has this name. That goes through many more, and stops after a moment: the newest are first."""
        names = dict((name, str(n)) for n, name in db.execute("select id, name from attributeDefinitions"))
        me, out, end = self.me(), [], time.perf_counter() + PATIENCE
        said = [who.strip(" <>")] if "@" in who else words.clean(who)
        long = max(said, key=len, default="").replace("%", "").replace("_", "")
        filters, args = ["m.deleted = 0"], []
        if long:
            filters.append("t.c3author like ?")
            args.append(f"%{long}%")
        if day:
            midnight = dt.datetime.combine(day, dt.time())
            filters.append("m.date >= ? and m.date < ?")
            args.extend(int(at.timestamp() * 1e6) for at in (midnight, midnight + dt.timedelta(days=1)))
        if term:
            filters.append("m.id in (select docid from messagesText where messagesText match ?)")
            args.append(term)
        db.set_progress_handler(lambda: int(time.perf_counter() >= end), 10000)
        for id, talk, date, key, attrs, folder, uri, text, subject, files, author, to in db.execute(
                "select m.id, m.conversationID, m.date, m.headerMessageID, m.jsonAttributes, f.name, f.folderURI, t.c0body, t.c1subject, t.c2attachmentNames, t.c3author, t.c4recipients "
                "from messages m join folderLocations f on f.id = m.folderID join messagesText_content t on t.docid = m.id where " +
                " and ".join(filters) + " order by m.date desc limit ?", (*args, newest)):
            if time.perf_counter() > end:
                break
            if OUT.search(str(uri)) or OUT.search(str(folder)):
                continue
            name, mail = sender(author)
            if who and not fits(who, Person(name, mail)):
                continue
            try:
                has = json.loads(attrs or "{}")
            except ValueError:
                has = {}
            flag = lambda what: bool(has.get(names.get(what, "")))
            out.append(Mail(str(key or ""), name, mail, str(to or ""), str(subject or ""), dt.datetime.fromtimestamp((date or 0) / 1e6), flag("read"), flag("repliedTo"), str(folder),
                            [x for x in str(files or "").split("\n") if x.strip()], str(text or ""), mail.casefold() in me, talk))
        return out

    def mails(self, who=""):
        """The newest mails, or those of everybody who can be meant by a name."""
        return self.ask(lambda db: self.rows(db, who))

    def local(self, who, about, day):
        """Newest local Inbox records first. Read-only, bounded, never action targets or a source of contacts."""
        if not self.home:
            return []
        end = time.perf_counter() + PATIENCE

        def records():
            for folder in ("Mail", "ImapMail"):
                root = self.home / folder
                for inbox in root.glob("*/Inbox"):
                    if time.perf_counter() >= end:
                        return
                    try:
                        if any(p.stat(follow_symlinks=False).st_file_attributes & 1024 for p in (root, inbox.parent, inbox)):
                            continue
                        if inbox.is_file():
                            # Skip the first, incomplete record of a large mailbox. Do not take
                            # an attached .eml for its own message or decode a huge attachment.
                            with inbox.open("rb") as f:
                                start = max(0, f.seek(0, 2) - 8 * 1024 * 1024)
                                f.seek(start)
                                data = f.read(8 * 1024 * 1024)
                            finish = len(data)
                            while finish > 0 and time.perf_counter() < end:
                                pos = data.rfind(b"\nFrom ", 0, finish) + 1
                                if not pos and (start or not data.startswith(b"From ")):
                                    break
                                first = data.find(b"\n", pos, finish)
                                if first > 0 and finish - first <= 512 * 1024:
                                    yield data[first+1:finish]
                                finish = pos - 1
                        else:
                            for folder_ in ("new", "cur"):
                                directory = inbox / folder_
                                if not directory.is_dir() or directory.stat(follow_symlinks=False).st_file_attributes & 1024:
                                    continue
                                for p in directory.iterdir():
                                    if time.perf_counter() >= end:
                                        return
                                    s = p.stat(follow_symlinks=False)
                                    if not s.st_file_attributes & 1024 and s.st_size <= 512 * 1024 and p.is_file():
                                        with p.open("rb") as f:
                                            yield f.read(512 * 1024)
                    except OSError:
                        continue

        out = []
        for raw in records():
            try:
                m = message_from_bytes(raw, policy=policy.default)
                if int(m.get("X-Mozilla-Status", "0"), 16) & 8 or not m.get("From"):
                    continue
                name, address = sender(m["From"])
                if not address or who and not fits(who, Person(name, address)):
                    continue
                at = parsedate_to_datetime(m["Date"]) if m.get("Date") else dt.datetime.min
                if at.tzinfo:
                    at = at.astimezone().replace(tzinfo=None)
                if day and at.date() != day:
                    continue
                part = m.get_body(preferencelist=("plain",))
                text = part.get_content() if part else ""
                out.append(Mail("", name, address, "", str(m.get("Subject", "")), at, False, False, "Inbox", [], text, False, ""))
            except (ValueError, LookupError, TypeError, OverflowError, RecursionError):
                continue
        return best(out, who, about)

    def search(self, who, about, day=None):
        """Thunderbird's global search first (also reaches beyond MOST), then its stored rows. Recheck every result."""
        term = max(re.findall(r"[^\W_]+", about.casefold()), key=len, default="")
        if len(term) > 1 and term.isascii() and term not in SAME:
            try:
                def query(db):
                    if db.execute("select 1 from sqlite_master where name='messagesText'").fetchone():
                        return self.rows(db, who, day=day, term=term.rstrip("s") + "*")
                    return []
                hits = best(self.ask(query), who, about)
                if hits:
                    return hits
            except Trouble:
                pass                            # not every Thunderbird build exposes the same full-text table
        return best(self.ask(lambda db: self.rows(db, who, day=day)), who, about)

    def people(self):
        """Everybody he has mail from or wrote to."""
        me = self.me()
        got = self.ask(lambda db: [Person(str(name or shown or ""), str(mail)) for mail, name, shown in db.execute("select i.value, c.name, i.description from identities i left join contacts c on c.id = i.contactID where i.kind = 'email' order by i.id")])
        out = {p.mail.casefold(): Person("" if p.name.casefold() == p.mail.casefold() else p.name, p.mail) for p in got}
        for m in self.mails():                  # somebody in his address book has no name there
            if m.mail and not out.get(m.mail.casefold(), Person("", "")).name:
                out[m.mail.casefold()] = Person(m.name, m.mail)
        return [p for key, p in out.items() if key not in me and not MACHINE.match(p.mail)]

    def own(self, mail="", most=3):
        """The last things he wrote, to this person if there are any: how he sounds."""
        mine = [m for m in self.ask(lambda db: self.rows(db)) if m.mine and m.text.strip()]
        return ([m for m in mine if mail and mail.casefold() in m.to.casefold()] or mine)[:most]

    # ---- the calendars
    def calendars(self):
        """The files with his appointments: the ones on this PC, and what it keeps of those on the net."""
        return [p for p in ((self.home / "calendar-data" / n) for n in ("local.sqlite", "cache.sqlite")) if self.home and p.is_file()]

    def ical(self):
        """All of it as calendar text (iCalendar), so that it is read by the same rules as every other calendar: one text for each file. ics.py does the repeating ones."""
        out = []
        for path in self.calendars():
            try:
                db = view(path)
                try:
                    out.append(self.text(db))
                finally:
                    db.close()
            except (sqlite3.DatabaseError, OSError) as e:
                raise Trouble("Thunderbird's calendar cannot be read just now") from e
        return [x for x in out if x]

    def entries(self, since, until):
        """What stands in the calendars on this PC between two days: [({who, by, mine, again}, title, start, end)]. Only what can be moved here, not what lies on the net."""
        out, me = [], self.me()
        db = view(self.home / "calendar-data" / "local.sqlite")
        try:
            who, again = {}, {x[0] for x in db.execute("select item_id from cal_recurrence")}
            for item, line in db.execute("select item_id, icalString from cal_attendees"):
                line = " ".join(str(line).split("\r\n "))
                mail = re.search(r"(?i)mailto:([^\s;>]+)", line)
                name = re.search(r'(?i)[;]CN="?([^";:]+)', line)
                who.setdefault(item, []).append((line.upper().startswith("ORGANIZER"), name[1] if name else mail[1] if mail else "", mail[1].casefold() if mail else ""))
            at = lambda us, zone: dt.datetime.fromtimestamp(us / 1e6, dt.timezone.utc).replace(tzinfo=None) if zone == "floating" else dt.datetime.fromtimestamp(us / 1e6)
            for id, title, start, end, zone, flags in db.execute("select id, title, event_start, event_end, event_start_tz, flags from cal_events where recurrence_id is null"):
                if (flags or 0) & 8 or not since - dt.timedelta(1) < at(start, zone) < until:
                    continue
                by = next(((n, m) for boss, n, m in who.get(id, ()) if boss), ("", ""))
                out.append((dict(who=[(n, m) for boss, n, m in who.get(id, ()) if not boss], by=by[0] or by[1], mine=not by[1] or by[1] in me, again=id in again), str(title or ""), at(start, zone), at(end, zone)))
        except (sqlite3.DatabaseError, OSError) as e:
            raise Trouble("Thunderbird's calendar cannot be read just now") from e
        finally:
            db.close()
        return sorted(out, key=lambda e: e[2])

    def replied(self):
        """The titles of the meetings of others that he has answered, as plain text."""
        me, out = self.me(), set()
        try:
            db = view(self.home / "calendar-data" / "local.sqlite")
            try:
                for title, line in db.execute("select e.title, a.icalString from cal_attendees a join cal_events e on e.id = a.item_id"):
                    line = str(line).replace("\r\n ", "")
                    if (m := re.search(r"(?i)mailto:([^\s;>]+)", line)) and m[1].casefold() in me and line.upper().startswith("ATTENDEE") and re.search(r"(?i)PARTSTAT=(?:ACCEPTED|DECLINED|TENTATIVE)", line):
                        out.add(plain(title))
            finally:
                db.close()
        except (sqlite3.DatabaseError, OSError):        # no calendar on this PC
            pass
        return out

    @staticmethod
    def text(db):
        def stamp(name, us, zone, whole):
            at = dt.datetime.fromtimestamp(us / 1e6, dt.timezone.utc)
            if whole:
                return f"{name};VALUE=DATE:{at:%Y%m%d}"
            if zone == "floating":
                return f"{name}:{at:%Y%m%dT%H%M%S}"
            return f"{name}:{at:%Y%m%dT%H%M%SZ}"
        lines, extra = ["BEGIN:VCALENDAR", "VERSION:2.0"], {}
        escaped = lambda text: re.sub(r"([\\;,])", r"\\\1", str(text)).replace("\r", "").replace("\n", "\\n")
        for item, key, value in db.execute("select item_id, key, value from cal_properties where key in ('LOCATION', 'DESCRIPTION')"):
            extra.setdefault(item, []).append(key + ":" + escaped(value.decode("utf-8", "replace") if isinstance(value, bytes) else value))
        for table in ("cal_recurrence", "cal_attendees"):
            for item, line in db.execute(f"select item_id, icalString from {table}"):
                extra.setdefault(item, []).append(" ".join(str(line).split("\r\n ")).strip() if table == "cal_attendees" else str(line).strip())
        for id, title, start, end, zone, last, flags, status in db.execute("select id, title, event_start, event_end, event_start_tz, event_end_tz, flags, ical_status from cal_events where recurrence_id is null"):
            whole = bool((flags or 0) & 8)                # CAL_ITEM_FLAG.EVENT_ALLDAY
            lines += ["BEGIN:VEVENT", f"UID:{escaped(id)}", f"SUMMARY:{escaped(title or '')}", stamp("DTSTART", start, zone, whole), stamp("DTEND", end, last, whole), *([f"STATUS:{status}"] if status else []), *extra.get(id, ()), "END:VEVENT"]
        return "\r\n".join(lines + ["END:VCALENDAR", ""]) if len(lines) > 2 else ""
