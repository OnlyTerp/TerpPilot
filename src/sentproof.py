"""One durable reservation per outward press. A lost reply is not permission to try again.

The runner keeps fingerprint(mid) in INTENT and passes bind(step, mid) to door.step.
Neither the text nor a yes belongs in the book. A page row number is never a service id.
"""
import hashlib
import hmac
import json
import re
import secrets
import sqlite3
import time
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path

import door
import settled
import tongue
import words
from pc import Trouble

BOOK = 'deliveries.db'
QUESTION = re.compile(r"(?:did (?:that|it|the (?:message|email|mail|reply)) (?:go (?:out|through)|send)|did you send (?:that|it)|was (?:that|it) sent|did (?:that|it) (?:get saved|save))")
CLAIM = re.compile(r"(?i)(?:^|[.!;]\s+)(?:(?:yes|done|okay|ok)[,!:.]?\s+)?(?:(?:i(?:'ve| have)? |we(?:'ve| have)? )?(?:successfully )?(?:sent|delivered|forwarded|posted|emailed)|(?:it|that|(?:the|your) (?:email|message|mail|reply)) (?:was |is |has been )?(?:sent|delivered|posted|went out))\b")
SAVED = re.compile(r"(?i)\b(?:i (?:added|scheduled|saved|moved|created) (?:it|that|the (?:meeting|appointment|event))|(?:it|that|the (?:meeting|appointment|event)) (?:was |is |has been )(?:added|saved|scheduled|moved|created|in your calendar))\b")
ASKS = re.compile(r"(?:(?:please|hey|so|and|okay|can you|could you) )*(?:what|who|whom|how|why|where|when|which|is|are|was|were|do|does|did|has|have|had|tell me (?:what|who|when|where|why|how|if|whether|about)|read|summari[sz]e|explain|show|find)\b")
SENDS = re.compile(r"\b(?:did you|have you|and (?:then )?(?:send|reply|answer|forward|write|post|tell|message|text|email|mail|invite|book|save|add|move|schedule))\b")
PRESSED = "I pressed Send, but I can't see whether it went out. Look in Sent before you send it again."
UNKNOWN = "I'm not sure it went out. I won't send it again."
UNSAVED = "I'm not sure the calendar saved it. I won't save it again."


@dataclass(frozen=True)
class Result:
    status: str = 'unknown'             # seen, absent (certainly not pressed), unknown
    fingerprint: str = ''
    place: str = ''
    at: float = 0
    id: str = ''


class NotSent(Trouble):
    """Send was pressed and it did not go out: the draft is still there, and nothing of it lies in Sent or in the Outbox.
    refused: the program itself said so. Without that the next card for the same mail warns that this one may still arrive."""
    def __init__(self, text, refused=False):
        super().__init__(text)
        self.refused = refused


class _Bound(dict):
    """Not a JSON field: a model cannot supply an attempt id or replay a receipt."""


def fingerprint(mid):
    if not isinstance(mid, str) or not mid:
        raise ValueError('A send needs its own attempt id')
    return hashlib.sha256(mid.encode()).hexdigest()


def bind(step, mid):
    step = _Bound(step)
    step.fingerprint = fingerprint(mid)
    return step


def carry(step, action):
    """A validator may replace the arguments, but never the runner's attempt identity."""
    if isinstance(step, _Bound) and action is not step:
        action = _Bound(action)
        action.fingerprint = step.fingerprint
    return action


def item(batch_fp, number):
    """One stable public lookup key per one-based row of a frozen approved list."""
    return fingerprint(f'{batch_fp}/{number}')


def bind_item(step, batch_fp, number):
    bound = _Bound(step)
    bound.fingerprint = item(batch_fp, number) if batch_fp else secrets.token_hex(32)
    return bound


def mark(key, *parts):
    return hmac.digest(key, json.dumps(parts, sort_keys=True, default=str).encode(), 'sha256').hex()


def child(parent, row):
    """A second accessible text node inside the control, not the next item on the page."""
    if row['role'] != 'Text' or not parent.get('at') or not row.get('at'):
        return False
    l, t, r, b = parent['at']
    x, y, u, v = row['at']
    return l <= x < u <= r and t <= y < v <= b


def identifier(value):
    # Opaque ids only. Never a title, address, URL, arbitrary response or UI element token.
    return value if isinstance(value, str) and re.fullmatch(r'[a-zA-Z0-9_+.:=-]{1,256}', value) else ''


@contextmanager
def book(data):
    try:
        with closing(sqlite3.connect(Path(data) / BOOK, timeout=2)) as db, db:
            db.execute('pragma synchronous=FULL')
            db.execute('begin immediate')
            db.execute('create table if not exists local (singleton integer primary key, salt blob not null)')
            db.execute('create table if not exists attempts (fp text primary key, place text, at real, content text, state text, service text)')
            db.execute('create index if not exists identical on attempts(content)')
            # Moving an existing calendar entry preserves its id. Only message ids are single-use.
            db.execute("create unique index if not exists claimed on attempts(place,service) where service != '' and substr(place,-8) != 'calendar'")
            db.execute('insert or ignore into local values (1, randomblob(32))')
            yield db, db.execute('select salt from local where singleton=1').fetchone()[0]
    except sqlite3.Error as e:
        raise Trouble("I couldn't keep a record of that send. Check before trying again.") from e


def forget(data, since):
    path = Path(data) / BOOK
    if not path.exists():
        return
    try:
        with book(data) as (db, _):
            db.execute('pragma secure_delete=ON')
            db.execute('delete from attempts where at>=?', (since,))
    except Trouble as e:
        if type(e.__cause__) is not sqlite3.DatabaseError:          # held by somebody, or the disk is full
            raise
        path.unlink()                                               # no record can be read out of it any more, so none is kept back from what he wants forgotten


def prior(db, content):
    return db.execute("select fp,state from attempts where content=? and state!='absent' order by rowid desc limit 1", (content,)).fetchone()


def unsupported(say, window, receipt, goal=''):
    """A planner's statement, even without a preceding press, is not a receipt.
    "When was this sent?" is about a mail that is there, and "it was sent on Tuesday" no claim of ours."""
    url = getattr(window, 'url', '') or ''
    if not url and say and native_mail(window) and CLAIM.search(say) and not receipt:
        import mailfiles
        if mailfiles.requested(goal):
            return UNKNOWN
    goal = ' '.join(words.clean(goal))
    if not url or not say or ASKS.match(goal) and not QUESTION.search(goal) and not SENDS.search(goal):
        return ''
    if CLAIM.search(say):
        import mailweb
        import teamchat
        if (mailweb.base(url) or teamchat.app_of(url)) and (not receipt or receipt.endswith('calendar')):
            return UNKNOWN
    if SAVED.search(say):
        import mailweb
        if mailweb.Mailweb.is_calendar(url) and not receipt.endswith('calendar'):
            return UNSAVED
    return ''


def private(host):
    import sent
    # host.private() silences textual logs for every calendar request, not just private windows.
    return bool(getattr(host.terppilot, 'guest', None) or sent.BOOK.here())


def outward(url, label):
    if not url:
        return ''
    import mailweb
    import teamchat
    send = mailweb.SEND.match(label) or teamchat.SEND.fullmatch(label)
    if mailweb.Mailweb.is_calendar(url) and (send or mailweb.SAVE.match(label)):
        return 'calendar'
    if send and mailweb.base(url) or teamchat.app_of(url) and (send or re.fullmatch(r'(?i)post(?: message)?', label)):
        return 'message'
    return ''


def native_mail(window):
    return str(getattr(window, 'app', '') or '').casefold() in ('thunderbird.exe', 'outlook.exe', 'olk.exe')


def interface(step, window, row):
    """A generic press in a supported app must take its normal send path and full card."""
    url = getattr(window, 'url', '') or ''
    native = native_mail(window)
    if not url and not native:
        return None
    do = step['do']
    keys = str(step.get('keys', '')).casefold() if do == 'key' else ''
    label = (row or {}).get('label') or ''
    if do == 'menu':
        label = step['path'][-1]
    if do == 'key':
        if keys not in ('enter', 'return', 'ctrl+enter', 'alt+s', 'ctrl+s', 'space'):
            return None
        rows = window.rows.values() if native and getattr(window, 'rows', None) is not None else getattr(window, 'body', ())
        row = next((r for r in rows if r.get('focused')), {})
        label = row.get('label') or ''
    elif do not in ('click', 'point', 'menu'):
        return None
    import mailweb
    import teamchat
    if native and not mailweb.Mailweb.is_calendar(url):
        # Native menu labels may contain an access key and a tab-separated shortcut.
        label = label.split('\t', 1)[0].replace('&', '').strip()
        button = do == 'menu' or (row or {}).get('role') in ('Button', 'SplitButton', 'MenuItem', 'Hyperlink')
        if keys == 'ctrl+s':
            return None
        if keys in ('ctrl+enter', 'alt+s') or button and (mailweb.SEND.match(label) or re.fullmatch(r'(?i)send now(?:\s*\([^)]*\))?', label)):
            return carry(step, dict(do='mail', act='send'))
        if not url:
            return None
    kind = outward(url, label)
    if app := teamchat.app_of(url):
        if keys in ('enter', 'return', 'ctrl+enter') and (not row or row.get('role') == 'Edit' and not label):
            raise Trouble('I cannot confirm where Enter would go. Nothing was sent.')
        if not (kind or keys in ('enter', 'return', 'ctrl+enter') and
                (teamchat.BOX[app].fullmatch(label) or teamchat.THREAD[app] and teamchat.THREAD[app].fullmatch(label))):
            return None
        v = teamchat.View(app, window)
        boxes = [b for b in (v.box, v.reply) if b and window.value_of(b).strip()]
        if not v.here or len(boxes) != 1 or v.reply and boxes[0] != v.reply:
            raise Trouble('I cannot identify one chat draft and its destination. Nothing was sent.')
        action = dict(do='chat', act='reply' if boxes[0] == v.reply else 'send', text=window.value_of(boxes[0]))
    elif mailweb.base(url) and (kind or keys in ('ctrl+enter', 'alt+s')):
        action = dict(do='mail', act='send')
    elif mailweb.Mailweb.is_calendar(url) and (kind or keys in ('ctrl+s', 'ctrl+enter')):
        action = dict(do='event', act='save')
    else:
        return None
    return carry(step, action)


class Ticket:
    """Made from the resolved target on the card. Never keep an approval across calls."""
    def __init__(self, host, step, place, target, text, subject=''):
        self.host, self.place, self.since = host, place, time.perf_counter()
        if private(host):
            raise Trouble("I can't keep a receipt in private mode. I didn't send or save anything.")
        self.before_press = getattr(step, 'before_press', None)
        self.target, self.named = target, ()            # named: the receivers that stand in the draft without an address
        self.fp = step.fingerprint if isinstance(step, _Bound) else secrets.token_hex(32)
        self.unknown = UNSAVED if place.endswith('calendar') else UNKNOWN
        with book(host.data) as (db, key):
            self.key = key
            self.content = self.digest(target, text, subject)
            self.previous = prior(db, self.content)
            if db.execute('select 1 from attempts where fp=?', (self.fp,)).fetchone():
                raise settled.Unsettled('unproven', "I already handled this attempt. Check its receipt; I won't repeat it.")
        self.warning = ''
        if self.previous:
            self.warning = '. ' + (tongue.MAY_COME if self.previous[1] == 'unknown' else tongue.IS_THERE)

    def is_it(self, target, text, subject, people=()):
        """Is a mail among the sent ones this one? The same text, subject and receivers. people: (name, address) as it shows them.
        Whom the draft showed by a name alone has to be there under that name, everybody else under his address, and nobody besides."""
        here, addresses = target
        if not self.named:
            return self.digest(target, text, subject) == self.content
        left = {m.casefold(): n for n, m in people}
        if set(left) != set(addresses) or any(left.pop(m, None) is None for m in self.target[1]) or len(left) != len(self.named):
            return False
        for name in self.named:
            hits = [m for m, n in left.items() if name.casefold() in (n.strip(" ,;").casefold(), m, m.partition("@")[0])]
            if len(hits) != 1:
                return False
            del left[hits[0]]
        return self.digest((here, self.target[1]), text, subject) == self.content

    def digest(self, target, text, subject=''):
        return mark(self.key, self.place, target, subject, len(text), text)

    def record(self, state):
        with book(self.host.data) as (db, _):
            if state != 'absent' and self.previous != prior(db, self.content):
                raise settled.Unsettled('unproven', 'Another attempt started while I was asking. I left this one alone.')
            if state == 'unknown':
                if not db.execute("update attempts set state='unknown',at=? where fp=? and state='absent' and content=?", (time.time(), self.fp, self.content)).rowcount:
                    raise settled.Unsettled('unproven', 'I cannot verify this reservation. I did not press again.')
            else:
                db.execute('insert into attempts values (?,?,?,?,?,?)', (self.fp, self.place, time.time(), self.content, state, ''))

    @contextmanager
    def approval(self):
        """A refusal before pressing is definite. Never turn a later error into a refusal."""
        self.record('absent')              # still a definite non-send until pressing() commits
        yield

    @contextmanager
    def pressing(self, verify=None):
        import comtypes
        import pilot
        if private(self.host):
            raise Trouble("I can't keep a receipt in private mode. I didn't send or save anything.")
        if self.before_press:
            self.before_press()
        control = verify() if verify else None
        self.host.terppilot.check()
        self.record('unknown')             # commit AND close before the irreversible operation
        try:
            door.before_effect(self.host.terppilot)
        except pilot.Halt:
            # The reservation exists. Only this attempt, before yielding, is
            # still a certain non-send; never downgrade an unproven press.
            with book(self.host.data) as (db, _):
                db.execute("update attempts set state='absent' where fp=? and content=? and state='unknown'", (self.fp, self.content))
            raise
        self.proven, self.pending = False, ''
        try:
            yield control
        except NotSent as e:
            if e.refused:
                with book(self.host.data) as (db, _):
                    db.execute("update attempts set state='absent' where fp=? and content=? and state='unknown'", (self.fp, self.content))
            raise
        except settled.Unsettled:               # it says more than we could
            raise
        except (OSError, Trouble, pilot.Stop, comtypes.COMError) as e:
            raise settled.Unsettled('unproven', self.unknown) from e
        if not self.proven:
            raise settled.Unsettled('unproven', self.unknown)

    def observed(self, service='', *, pending=False):
        """Only after the adapter correlated the service's reply or a new, own, exact row."""
        service = identifier(service)
        if pending and service == self.pending:
            return
        self.pending = service
        with book(self.host.data) as (db, _):
            changed = db.execute("update attempts set service=?,state=? where fp=? and state='unknown' and (service='' or service=?)",
                                 (service, 'unknown' if pending else 'seen', self.fp, service)).rowcount
            self.proven = bool(changed and not pending)
        if self.proven:
            self.host.terppilot.delivery = self.place


def lookup(host, fp=None, window=None):
    """Read only on the service. No record is unknown, never evidence that nothing went out.

    After a crash only an id already tied to THIS attempt can promote an unknown.
    Equal text from another send, however recent, is not enough.
    """
    import comtypes
    import pilot
    if private(host) or not (Path(host.data) / BOOK).exists():
        return Result()
    try:
        with book(host.data) as (db, key):
            fields = 'select state,fp,place,at,service,content from attempts '
            row = (db.execute(fields + 'order by rowid desc limit 1') if fp is None else db.execute(fields + 'where fp=?', (fp,))).fetchone()
        if not row:
            return Result()
        result = Result(*row[:5])
        if result.status == 'unknown' and (window is not None or result.place.startswith('connector:')):
            part = 'teamchat' if result.place in ('slack', 'teams', 'discord', 'whatsapp') else 'servers' if result.place.startswith('connector:') else 'mailweb'
            owner = getattr(host, 'addons', {}).get(part)
            if owner and owner.received(window, result, key, row[5]) and result.id:
                with book(host.data) as (db, _):
                    if db.execute("update attempts set state='seen' where fp=? and service=? and state='unknown'", (result.fingerprint, result.id)).rowcount:
                        return Result('seen', *row[1:5])
        return result
    except (Trouble, OSError, pilot.Stop, comtypes.COMError):
        return Result()


def answer(host, window):
    receipt = lookup(host, window=window)
    calendar = receipt.place.endswith('calendar')
    if receipt.status == 'seen':
        return 'Yes, I verified the calendar change.' if calendar else 'Yes, I verified that it went out.'
    if receipt.status == 'absent':
        return 'No, I did not save it.' if calendar else 'No, I did not send it.'
    raise settled.Unsettled('unproven', UNSAVED if calendar else UNKNOWN)
