"""Attach through the draft's own controls. A chooser closing is not evidence of an upload."""
import hashlib
import re
import time
from collections import Counter
from email.utils import getaddresses

import door
import mailfiles
import mailstore
import sentproof
import undo
from pc import Trouble

ATTACH = re.compile(r'(?i)(?:attach(?: (?:a )?files?)?|choose files?|browse[.]*|dateien? anhängen|anfügen|adjuntar archivos?|joindre des fichiers)(?:\s*\([^)]*\))?')
BROWSE = re.compile(r'(?i)(?:browse this computer|(?:from )?this computer|upload from (?:this )?(?:computer|device)|diesen computer durchsuchen)')
BUSY = re.compile(r'(?i)\b(?:uploading|upload in progress|scanning|attaching|processing|cancel upload|still loading)\b')
FAILED = re.compile(r'(?i)\b(?:too large|too big|exceeds? (?:the )?.*limit|upload failed|failed to (?:attach|upload)|could not (?:attach|upload)|blocked attachment|attachment error)\b')
REMOVE = re.compile(r'(?i)^(?:remove|delete) (?:attachment|file)(?:[: ,]+(.+))?$')
SIZE = re.compile(r'(?i)^(.+?)[ ,(]+([0-9]+(?:[.,][0-9]+)?)\s*(bytes?|[km]i?b|b)\)?$')


def measured(label):
    label = re.sub(r'(?i)^(?:attachment[: ]+|preview attachment )', '', ' '.join(label.split()))
    match = SIZE.fullmatch(label)
    if not match:
        return None
    name = re.sub(r' (?=\.\w{1,10}$)', '', match[1]).rstrip(',')
    return name, match[2].replace(',', '.'), match[3].lower()


def attachment_row(role, label):
    return (role == 'Button' and REMOVE.fullmatch(label.strip()) or
            role in ('ListItem', 'Group', 'Button', 'Text') and measured(label))


def matches(rows, files):
    """Use the client's units and precision. Multiplicity matters, also for two namesakes."""
    left = list(files)
    for name, number, unit in rows:
        places = len(number.partition('.')[2])
        divisor = 1024 if unit.startswith('k') else 1048576 if unit.startswith('m') else 1
        for i, f in enumerate(left):
            if name == f.name and f'{f.size / divisor:.{places}f}' == number:
                left.pop(i)
                break
        else:
            return False
    return not left


def picker(hwnd):
    import pickers
    windows = [b for h in pickers.tops() if hwnd in pickers.owners(h) and (b := pickers.file_window(h)) and b.kind == 'file']
    if len(windows) > 1:
        raise Trouble('Several file windows are open. I did not choose a file.')
    return windows[0] if windows else None


def choose(host, hwnd, file):
    import pickers
    box = undo.until(lambda: picker(hwnd), 6)
    if not box:
        raise Trouble('The file chooser did not open. The draft was not sent.')
    def same():
        file.check()
        return hwnd in pickers.owners(box.at)
    pickers.Pickers(host).confirm(box, str(file.staged), unchanged=same)


class Surface:
    def __init__(self, web, window, program):
        self.web, self.window, self.program = web, window, program
        self.bird = program is web.app.bird
        self.lay = None                         # how much stood in the files of Sent and the Outbox before
        self.place = program.NAME if program else self.home()

    def home(self):
        import mailweb
        return mailweb.base(self.window.url)

    def draft(self):
        if self.program:
            return self.program.draft(full=True)
        now = self.window.steady()
        if not self.place or self.home() != self.place:
            raise Trouble('The mailbox changed. Nothing was sent.')
        return self.web.draft(now)

    def rows(self):
        """Only the controls around this editor. Never let message text certify a file."""
        w = self.window.steady()
        editor = self.web.editor(w)
        if not editor or self.home() != self.place:
            raise Trouble('The draft is no longer open here.')
        rows = w.body
        at = next(n for n, r in enumerate(rows) if r['id'] == editor['id'])
        start = next((n + 1 for n in range(at - 1, -1, -1) if rows[n]['role'] in ('Header', 'Document', 'DataItem', 'CheckBox')), 0)
        return [r for r in rows[start:] if r.get('web') and (r['role'] not in ('Edit', 'Document', 'ComboBox', 'Hyperlink')
                or r['role'] == 'Edit' and re.fullmatch(r'(?i)choose files?', r['label'] or '') and not r.get('value'))]

    def bucket(self):
        p = self.program
        return p.parts(p.part(p.writing()[1], 'attachmentBucket'), 30003, 50007)

    def read(self):
        if self.bird:
            return [measured(e.CurrentName or '') for e in self.bucket()]
        if self.program:
            return [(str(a.FileName), str(a.Size), 'bytes') for a in self.program.each(self.program.writing().Attachments) if not self.program.tag(a, '7FFE000B', False)]
        found, removes = [], []
        for r in self.rows():
            label = (r['label'] or '').strip()
            if r['role'] in ('ProgressBar', 'StatusBar', 'Button', 'Text', 'Alert', 'ListItem'):
                if FAILED.search(label):
                    raise Trouble('Upload failed or too large. The draft was not sent.')
                if r['role'] == 'ProgressBar' or BUSY.search(label):
                    return [None]
            if r['role'] == 'Button' and (m := REMOVE.fullmatch(label)):
                removes.append(m[1])
            elif r['role'] in ('ListItem', 'Group', 'Button', 'Text') and (size := measured(label)):
                found.append(size)
            elif r['role'] in ('ListItem', 'Button') and re.match(r'(?i)(?:preview attachment|remove (?:file|attachment)|attachment:)', label):
                return [None]
        if removes and (len(removes) != len(found) or Counter(x for x in removes if x) - Counter(x[0] for x in found)):
            return [None]
        return found

    def holds(self, files):
        rows = self.read()
        return all(rows) and matches(rows, files)

    def add(self, file):
        import mailweb
        p, window = self.program, self.window
        if p and not self.bird:
            p.writing().Attachments.Add(str(file.staged), 1)  # olByValue
            return
        hwnd = p.writing()[0]['window_id'] if p else window.at['window_id']
        if picker(hwnd):
            raise Trouble('A file chooser is already open. I left it alone.')
        if p:
            x, root = p.writing()
            p.paper(root).SetFocus()
            p.key(x, 'ctrl+shift+a')
        else:
            rows = self.rows()
            buttons = [r for r in rows if (mailweb.own(r) or r['role'] == 'Edit') and ATTACH.fullmatch(r['label'] or '')]
            if len(buttons) != 1:
                raise Trouble('I cannot identify the draft’s Attach button. It was not sent.')
            window.click(buttons[0])
            def opened():
                self.web.terppilot.check()
                if picker(hwnd):
                    return True
                return next((r for r in self.rows() if mailweb.own(r) and BROWSE.fullmatch(r['label'] or '')), None)
            option = undo.until(opened, 4, .08)
            if isinstance(option, dict):
                window.click(option)
        choose(self.web.host, hwnd, file)

    def remove(self, file):
        p = self.program
        if self.bird:
            x, _ = p.writing()
            rows = [e for e in self.bucket() if (size := measured(e.CurrentName or '')) and matches([size], [file])]
            if len(rows) != 1:
                raise Trouble('I cannot identify the previous attachment. Nothing was sent.')
            rows[0].SetFocus()
            p.key(x, 'delete')
        elif p:
            some = p.writing().Attachments
            next(a for a in reversed(list(p.each(some))) if str(a.FileName) == file.name and int(a.Size) == file.size).Delete()
        else:
            buttons = [r for r in self.rows() if r['role'] == 'Button' and (m := REMOVE.fullmatch(r['label'] or '')) and m[1] == file.name]
            if len(buttons) != 1:
                raise Trouble('I cannot take the previous attachment out safely. Nothing was sent.')
            self.window.click(buttons[0])

    def sent(self):
        p = self.program
        if self.bird:
            return [m for m in p.mails() if m.mine and m.id and mailstore.SENT.fullmatch(m.folder)]
        return p.newest(p.SENT, True, most=20)

    def proof(self, before, draft, files):
        who, subject, body = draft
        for m in [*self.sent(), *(self.program.store.outgoing(self.lay) if self.bird and self.lay is not None else ())]:
            if self.bird and not isinstance(m, mailstore.Mail):         # new in the file of Sent or of the Outbox, before the index has it
                raw, m = m, mailstore.Mail(str(m['Message-ID'] or ''), '', '', '', ' '.join(str(m['Subject'] or '').split()), None, True, False, '', [], '', True, '')
            else:
                raw = None
            if not m.id or m.id in before or m.subject != subject:
                continue
            if self.bird:
                raw = raw or self.program.raw(m)
                if not raw:
                    continue
                addresses = [address for _, address in getaddresses([str(raw[k]) for k in ('To', 'Cc', 'Bcc') if raw[k]])]
                payloads = [(part.get_filename(), part.get_payload(decode=True) or b'') for part in raw.iter_attachments()]
                if Counter((n, hashlib.sha256(b).digest()) for n, b in payloads) != Counter((f.name, f.digest) for f in files):
                    continue
                attached = [(n, str(len(b)), 'bytes') for n, b in payloads]
                part = raw.get_body(preferencelist=('plain',))
                text = part.get_content() if part else m.text
            else:
                item = self.program.item(m)
                addresses = [self.program.address(r.AddressEntry, r.Address) for r in self.program.each(item.Recipients)]
                attached = [(str(a.FileName), str(a.Size), 'bytes') for a in self.program.each(item.Attachments) if not self.program.tag(a, '7FFE000B', False)]
                text = item.Body
            if (Counter(a.casefold() for a in addresses) == Counter(a.casefold() for _, a in who) and matches(attached, files)
                    and ' '.join(text.split()).startswith(' '.join(body.split()))):
                return m.id


class Delivery:
    def __init__(self, surface, draft, batch, previous=None):
        self.surface, self.draft, self.batch, self.previous = surface, draft, batch, previous
        self.web, self.since = surface.web, time.perf_counter()
        self.loaded = previous.files[:] if previous else []
        self.renewed = False

    def verify(self, files):
        door.still_wanted(self.web.terppilot, self.since)
        self.batch.check()
        if self.surface.draft() != self.draft or not self.surface.holds(files):
            raise Trouble('The draft or its files changed. Check them and ask again; nothing was sent.')

    def ready(self, files):
        def there():
            self.web.terppilot.check()
            return self.surface.holds(files)
        if not undo.until(there, 40, .15):
            raise Trouble('A file is missing, is the wrong size or is still uploading. The draft was not sent.')

    def approve(self, send, warning='', *, page_card=None):
        self.send, self.warning, self.page_card = send, warning, page_card
        try:
            self.show()
        except mailfiles.Changed:
            self.renew()

    def renew(self):
        if self.renewed:
            raise Trouble('The files keep changing. Check them before sending. Nothing was sent.')
        self.renewed = True
        self.batch = self.batch.refreshed()
        self.show()

    def show(self):
        who, subject, text = self.draft
        if not who or not all(m for _, m in who):
            raise Trouble('I need the complete recipient addresses before attaching anything.')
        to = ', '.join(mailstore.addressed([person])[0] for person in who)
        self.verify(self.loaded)
        picture = ''
        if self.page_card:
            what, subject, unchanged, note, picture = self.page_card
            unchanged()
        else:
            what = f'Send your email to {to} with these files' if self.send else f'Upload files to the draft for {to} only, without sending'
        lines = self.batch.card(to, subject, text, receivers=note if picture else '')
        if self.loaded and self.previous is not self.batch:
            lines.insert(2, 'Replace: ' + ', '.join(f.name for f in self.loaded))
        if self.renewed:
            what = 'A file changed. Upload the new files? ' + what
        self.web.ask(what + self.warning, lines=lines, **(dict(picture=picture) if picture else {}))
        self.verify(self.loaded)
        if self.page_card:
            unchanged()
        if self.previous is not self.batch:
            while self.loaded:
                self.verify(self.loaded)
                self.surface.remove(self.loaded[-1])
                self.loaded.pop()
                self.ready(self.loaded)
            for file in self.batch.files:
                self.verify(self.loaded)
                if self.page_card:
                    unchanged()
                self.surface.add(file)
                self.loaded.append(file)
                self.ready(self.loaded)
        self.verify(self.batch.files)
        self.web.enclosed = self

    def before_send(self):
        try:
            self.verify(self.batch.files)
        except mailfiles.Changed:
            self.renew()
            self.verify(self.batch.files)


def specs(step):
    keys = [k for k in ('attach', 'files', 'attachments') if k in step]
    if len(keys) > 1:
        raise Trouble('Use a single list of attachments.')
    return step[keys[0]] if keys else None


def existing(web, step, window, program=None):
    surface = Surface(web, window, program)
    if surface.holds([]):
        previous = web.enclosed
        if previous and previous.surface.place == surface.place and previous.draft == surface.draft():
            raise Trouble('The requested files are missing. Use attach on the draft before sending.')
        return None
    return prepare(web, step, window, program)


def prepare(web, step, window, program=None):
    previous = web.enclosed
    spec = specs(step)
    surface = Surface(web, window, program)
    draft = surface.draft()
    old = previous.batch if previous and previous.surface.place == surface.place and draft == previous.draft and surface.holds(previous.batch.files) else None
    if spec is None and old:
        order = mailfiles.request(web.host)
        if order != old.order and not mailfiles.sending(order, draft[0]):
            raise Trouble('Please say whether to send the draft with these files.')
        old.order = order
        return Delivery(surface, draft, old, old)
    if not old and not surface.holds([]):
        raise Trouble('The draft already has attachments I cannot verify. I left it unsent.')
    return Delivery(surface, draft, mailfiles.Batch(web.host, spec, draft[0]), old)


def arrival(surface, draft, files=()):
    """Before Send is pressed: what lies in Sent now. Gives the look that finds this very mail there afterwards, by who gets it, its subject, its text and its files: its number, or nothing."""
    before = {m.id for m in surface.sent()}
    if surface.bird:
        surface.lay = surface.program.store.lies()
    return lambda: surface.proof(before, draft, files)


def native(program, step, delivery, draft):
    s = delivery.surface if delivery else Surface(program.web, None, program)
    who, subject, text = delivery.draft if delivery else draft
    ticket = sentproof.Ticket(program.host, step, 'thunderbird' if s.bird else 'outlook-classic', sorted(m.casefold() for _, m in who), text, subject)
    with ticket.approval():
        if delivery:
            delivery.approve(True, ticket.warning)
        else:
            card = draft, program.whole, program.files_in, (more := program.beside())
            to, all_ = mailstore.addressed(who)
            listed = '\n'.join(mailfiles.attachments(mailfiles.request(program.host)))
            program.web.ask(f'Send your email to {to}' + ticket.warning, all_ + f'Subject: {subject or "(none)"}\n{listed}\nMessage: {program.whole or text or "nothing of your own"}' + ''.join(f' ... {x}' for x in more))
    ticket.unknown = sentproof.PRESSED
    def ready():
        # The copy in Sent quotes earlier mail differently. Take its baseline before the last draft check.
        if not delivery:
            look = program.arrival(draft)
            door.same(card, lambda: (program.draft(), program.whole, program.files_in, program.beside()), 'the mail changed while I asked', 'it was not sent')
            if not s.holds([]):
                raise Trouble('The files changed. I left the draft unsent.')
            return look
        proof = (who, subject, program.draft()[2] if s.bird else text)
        batch = delivery.batch
        look = arrival(s, proof, batch.files)
        delivery.before_send()
        if batch is not delivery.batch:
            look = arrival(s, proof, delivery.batch.files)
            delivery.verify(delivery.batch.files)
        return look
    with ticket.pressing(ready) as look:
        seen = program.dispatch(look, sum(f.size for f in delivery.batch.files) if delivery else 0)
        if seen:
            ticket.observed(hashlib.sha256(seen.encode()).hexdigest())
    program.web.enclosed = None
