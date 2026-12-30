"""Labelled data for formfill. A document is data, never requests or button names."""
import csv
import io
import json
import re
import threading
import time
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile, BadZipFile

import gaming
import pc
import privacy
import sent
import settled
import tidy
import words
from pc import Trouble


PERSONAL = re.compile(r"(?i)\b(?:id(?:number)?|identification|identity|passport|ssn|social security|national insurance|taxpayer|tin|ein|aadhaar|aadhar|otp|(?:driver'?s?|driving) licen[cs]e|account (?:no|number)|iban|routing number|signature|sign here|signed by|signatory|i (?:hereby )?(?:declare|certify|attest)|cv[cv]2?|pin|password|passcode|card ?(?:no|num(?:ber)?)|cc ?(?:exp|num(?:ber)?|csc))\b")
PRIVATE = 'form-values.bin'
LOCK = threading.RLock()
LABEL = r"[\w][\w .'’&/#()\-]{0,78}?"
SEPARATOR = r"\s*(?::|\bis\s+)\s*"
FIRST = re.compile(rf"({LABEL}){SEPARATOR}(.*)", re.I)
SUFFIXES = {'.csv', '.tsv', '.xlsx', '.eml', '.pdf'}
COUNTRIES = {name.casefold(): names[0] for names in [('United States', 'United States of America', 'USA', 'US', 'U.S.A.'), ('United Kingdom', 'UK', 'GB', 'Great Britain'), ('Germany', 'DE', 'Deutschland'), ('New Zealand', 'NZ'), ('France', 'FR'), ('Canada', 'CA'), ('Australia', 'AU'), ('India', 'IN'), ('Chile', 'CL')] for name in names}


def personal(row, name=''):
    fields = (name, row.get('label'), row.get('hint'), row.get('automation_id'))
    # An "email ID" can only receive a validated email address in a draft.
    # Bulk and other callers without that check still treat any ID as private.
    email = re.fullmatch(r'(?i)e[ -]?mail id', name)
    text = ' '.join(str(x or '') for x in fields if not email or not re.fullmatch(r'(?i)e[ -]?mail id[ :*]*', str(x)))
    text = re.sub(r'(?<=[a-z])(?=[A-Z])|[_-]', ' ', text)
    return bool(row.get('is_password') or PERSONAL.search(text) or privacy.BOX.search(text))


# Drop format examples, not qualifiers like "billing" and "shipping".
HINT = re.compile(r'(?i)\s*\((?:yyyy[-/]mm[-/]dd|dd[-/]mm[-/]yyyy|hh:mm|including area code|digits only|between -?\d+ and \d+ by step [\d.]+|(?:e\.g\. )?[\w.]+@[\w.]+)\)$')
ALIASES = {'full name': 'name', 'requester name': 'name', 'requester email': 'email',
           'contact number': 'phone', 'town or city': 'city', 'zip canada': 'zip', 'pincode': 'zip',
           'number of guests': 'guests', 'position registered as': 'position', 'describe the issue': 'description',
           'phone preferred': 'preferred phone', 'landline secondary': 'secondary phone', 'phone secondary': 'secondary phone',
           'vorname first name': 'first name', 'nachname last name': 'last name', 'geburtsdatum': 'birthday',
           'firstname': 'first name', 'lastname': 'last name', 'applicant name': 'name', 'guest name': 'name', 'caller': 'name',
           'contact email': 'email', 'applicant email': 'email', 'work email': 'email', 'contact line': 'phone', 'ph no': 'phone',
           'student d o b': 'birthday', 'student birthday': 'birthday', 'street': 'address', 'street address': 'address',
           'whatsapp number': 'whatsapp', 'traveler': 'name', 'passenger': 'passenger name', 'input your age years': 'age',
           'no of guests': 'guests', 'party size': 'guests', 'guests in party': 'guests', 'requested username': 'username',
           'check in': 'check in date', 'check out': 'check out date', 'arrival': 'check in date', 'departure': 'check out date'}


def key(label):
    from formfill import like
    k = like(HINT.sub('', re.sub(r'(?i)\s*\(\s*optional\s*\)\s*$', '', label)).replace('_', ' '))
    k = re.sub(r'^(?:(?:enter|type|select) (?:your )?|your )', '', k)
    return ALIASES.get(k, k)


def pairs(text, spoken=False):
    lines = re.split(rf'(?:\s*;\s*|\s*,\s*|\s+and\s+)(?={LABEL}{SEPARATOR})', text, flags=re.I) if spoken else text.splitlines()
    out, stale = [], False
    for line in lines:
        line = line.strip()
        if not spoken:
            # An old record may have exactly the same labels as the new one.
            heading = line.strip(' =#-')
            if re.match(r'(?i)^(?:previous|old|former|superseded|outdated|stale)\b[^:]*:?\s*$', heading):
                stale = True
                continue
            if not line or re.match(r'(?i)^(?:new|current|updated)\b', heading):
                stale = False
            if stale:
                continue
        if m := FIRST.fullmatch(line):
            label, value = m[1].strip(), m[2].strip()
            if not spoken and label.casefold() == 'geburtsdatum' and re.fullmatch(r'\d\d\.\d\d\.\d{4}', value):
                try:
                    value = datetime.strptime(value, '%d.%m.%Y').date().isoformat()
                except ValueError:
                    value = ''
            # A mailing address with a separate unit, town, county and UK postcode.
            # Only use this structured layout when the source identifies it as current.
            if not spoken and re.fullmatch(r'(?i)(?:current|new) address(?: effective \d{4}-\d\d-\d\d| \(updated \d{1,2} [a-z]+ \d{4}\))?', label):
                parts = [part.strip() for part in value.split(',')]
                if (len(parts) == 5 and re.match(r'^\d+\w? ', parts[0]) and re.match(r'(?i)^(?:flat|apt|unit|suite) ', parts[1])
                        and re.fullmatch(r'(?i)[a-z]{1,2}\d[a-z\d]? \d[a-z]{2}', parts[-1])):
                    out.extend(zip(('Address line 1', 'Address line 2', 'City', 'County', 'Postcode'), parts))
                elif (len(parts) == 2 and re.fullmatch(r"(?i)\d+\w? [\w .'-]+ (?:street|road|row|lane|avenue|way|drive|court)", parts[0])
                      and re.fullmatch(r"[^\W\d_]+(?:[ '-][^\W\d_]+)*", parts[1])):
                    out.extend(zip(('Address', 'City'), parts))
            out.append((label, value))
    return out


def private_value(text):
    from formcheck import LONG
    return privacy.secret(text) or any(privacy.luhn(m[0]) for m in LONG.finditer(text))


def labelled(items, source):
    from formcheck import LONG
    out = {}
    for label, value in items:
        k = key(label)
        if not k or personal({}, label):
            continue
        text = str(value if value is not None else '').strip()
        international = 'phone' in k.split() and re.fullmatch(r'\+[1-9](?:[ .()-]*\d){6,14}', text)
        if (not text or len(text) > 240 or not text.isprintable() or private_value(text) or LONG.search(text) and not international
                or re.search(r'^[=@]|\ufffd', text)
                or re.search(r'(?i)\b(?:unknown|unreadable|n/a|not applicable|unsure|superseded|obsolete|unconfirmed|tentative|stale|outdated|maybe|uncertain|not sure)\b', text)
                or k != 'message' and re.search(r'(?i)\b(?:none|missing|or)\b|[?;]', text)):
            text = ''
        if k in out and out[k][0] != text:
            text = ''
        out[k] = text, source
    return out


def mail_values(message, source, order):
    """One message, never a quoted conversation. Its sender need not be the person filling the form."""
    part = message.get_body(('plain',))
    if part is None:
        raise Trouble('that message needs a plain-text body')
    text = part.get_content()
    if re.search(r'(?im)^(?:>+|from:|on .+ wrote:|[- ]+(?:original|forwarded) message)', text) or re.search(
            r'(?i)\b(?:two|multiple|several|both|different) (?:accounts|people|contacts|customers|employees|applicants)\b|\b(?:same name|namesakes?)\b', text + '\n' + order):
        raise settled.Unsettled('ask', 'There may be more than one person here. Which single message or record should I use?')
    items = pairs(text)
    senders = message.get_all('From', [])
    if len(senders) == 1 and not senders[0].defects and len(senders[0].addresses) == 1:
        who, = senders[0].addresses
        name = who.display_name.strip()
        if name and re.fullmatch(r"[^\W\d_]+(?:[ '-][^\W\d_]+)+", name):
            if re.search(rf'(?i)\b(?:another|two|both) {re.escape(name)}(?:es|s)?\b', text + '\n' + order):
                raise settled.Unsettled('ask', 'More than one person has that name. Which contact should I use?')
            if re.search(r"(?i)\bsender(?:['’]s)? name\b", order):
                items.append(('From', name))
                if len(items) == 1 and re.search(r'(?i)\b(?:the|their|his|her) message\b', order):
                    # He asked for the message itself. Omit only a greeting, never select a sentence or summarize.
                    body = re.sub(r'(?i)^(?:hi|hello|dear)\b[^\n]{0,48},\s*\n', '', text.strip())
                    if not PERSONAL.search(body) and not privacy.BOX.search(body):
                        items.append(('Your message', ' '.join(body.split())))
            # A business mailbox, a forwarded request and an address in a footer are not proof of identity.
            if (re.search(rf"(?i)\b(?:my name is|i am|i'm) {re.escape(name)}(?=[,.\n]|$)", text)
                    or re.search(r"(?i)\bi (?:would like|want) to register\b", text) and re.search(rf'(?im)^{re.escape(name)}\s*$', text)
                    or re.search(rf'(?i)\b(?:named|called|from) {re.escape(name)}\b', order)
                    or re.search(r'(?i)\b(?:please )?book me (?:in )?for\b', text)):
                items.extend((('Name', name), ('Email', who.addr_spec)))
    for m in re.finditer(r"(?i)\b(?:my account is under the name|the contact I'd like on file is) ([^\W\d_]+(?:[ '-][^\W\d_]+)+)(?=[.!?\n]|$)", text):
        items.append(('Name', m[1]))
    for m in re.finditer(r'(?i)\b(?:my (?:desk )?(?:phone|mobile|telephone)(?: number)? is|you can reach me on) (\+?\d[\d .()-]*\d)(?= if\b|[.!?,]|$)', text):
        items.append(('Phone', m[1]))
    for m in re.finditer(r'(?i)\bthe event is on (\d{4}-\d\d-\d\d)(?= and |[.\n]|$)', text):
        items.append(('Event date', m[1]))
    for m in re.finditer(r'(?i)\b(?:my session|the session I want) starts at (\d\d:\d\d)(?=\.|$)', text):
        items.append(('Time slot', m[1]))
    for m in re.finditer(r'(?i)\bbook me (?:in )?for (event \d+)\b', text):
        items.append(('Event', m[1]))
    for m in re.finditer(r'(?i)\bcontact(?: email)? is ([\w.+-]+@[\w-]+(?:\.[\w-]+)+)(?=[.,;\s]|$)', text):
        items.append(('Contact information', m[1]))
    for m in re.finditer(r'(?i)\b(?:applying for|joining) (?:the )?([a-z]+(?: [a-z]+){0,4}?) (?:role|position|next (?:week|month|year))\b', text):
        items.append(('Aspiring position', m[1]))
    return labelled(items, source)


def pdf_values(doc, source, order):
    """Combine name parts only for an explicit correction with unchanged first and last names."""
    record = labelled((pair for page in doc.pages for pair in pairs(page.extract_text())), source)
    if ('name' not in record and 'middle name' not in record and record.get('requested change', ('',))[0].casefold() == 'middle name'
            and not {'corrected first name', 'corrected last name'} & record.keys() and re.search(r'(?i)\bfull name\b', order)
            and re.search(r'(?i)\bmiddle name\b', order) and re.search(r'(?i)\b(?:changed|new|corrected|correction)\b', order)):
        base = record.get('employee', ('',))[0].split()
        middle = record.get('corrected middle name', ('',))[0]
        if (len(base) == 2 and all(re.fullmatch(r"[^\W\d_]+(?:[-'][^\W\d_]+)*", x) for x in (*base, middle))
                and all(record.get(k, (x,))[0] == x for k, x in zip(('first name', 'last name'), base))):
            record['name'] = ' '.join((base[0], middle, base[1])), source
    return record


def named_row(rows, order):
    """Only a unique whole name explicitly requested, never a first name or the first match."""
    found = []
    for row in rows:
        name = row.get('name', ('',))[0]
        if not re.fullmatch(r"[^\W\d_]+(?:[ '-][^\W\d_]+)+", name) or ' ' not in name:
            return None
        if re.search(rf"(?i)\b(?:for|from|about)\s+{re.escape(name)}(?=$|[.,!?;])", order):
            found.append(row)
    return found[0] if len(found) == 1 else None


def normalized(form, f, text):
    """Only a whole value. No fuzzy choices, partial numbers or locale guesses."""
    from formfill import shape
    from formcheck import CONSENT
    if not text or f.his or f.kind == 'tick' or CONSENT.search(f.name):
        return ''
    k = key(f.name)
    if re.search(r'\b(?:date|birthday)\b', k):
        import paperwork
        text = paperwork.value('date', text) or ''
    elif k in ('time', 'time slot'):
        if not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', text):
            return ''
    elif 'phone' in k.split():
        text = re.sub(r'[() .-]', '', text if re.fullmatch(r'\+?[\d() .-]+', text) else shape(text, f))
        if not re.fullmatch(r'\+?\d{5,15}', text) or private_value(text):
            return ''
        if f.row['role'] == 'Spinner' and text.startswith(('+', '0')):
            return ''   # a number control cannot preserve the calling prefix
    elif 'email' in k.split():
        text = shape(text, f)
        if not re.fullmatch(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+', text):
            return ''
    elif k == 'zip':
        if not re.fullmatch(r'(?i)[a-z\d][a-z\d -]{0,11}', text):
            return ''
    elif f.row['role'] in ('Spinner', 'Slider') or re.search(r'\b(?:quantity|qty|amount|total|price|hours|rating|age|height|weight|guests)\b', k):
        if k == 'guests':
            text = re.sub(r'(?i)(?<=\d) guests?$', '', text)
        if re.fullmatch(r'[A-Za-z ]+', text):
            tokens = words.numbers(text)
            if len(tokens) == 1:
                text = tokens[0]
        if not re.fullmatch(r'-?\d+(?:[.,]\d+)?', text) or re.fullmatch(r'-?\d{1,3}[.,]\d{3}', text):
            return ''
        text = format(Decimal(text.replace(',', '.')), 'f')
        if '.' in text:
            text = text.rstrip('0').rstrip('.')
    country = 'country' in k.split()
    def canonical(v):
        return COUNTRIES.get(v.casefold(), v).casefold() if country else v.casefold()
    if f.kind in ('list', 'choice'):
        hits = [x for x in form.choices(f) if canonical(x) == canonical(text)]
        return hits[0] if len(hits) == 1 else ''
    if country:
        return COUNTRIES.get(text.casefold(), text if len(text) > 3 else '')
    return text


def local(host, name):
    import paperwork
    pdf = host.addons.get('pdfform')
    if not pdf:
        raise Trouble('turn on PDF forms to read a local document')
    if name.casefold() == 'open pdf':
        files = set()
        for info in host.desktop.windows():
            if not gaming.closed(info['window_id']) and info['app_name'].casefold() in ('chrome.exe', 'msedge.exe', 'firefox.exe', 'brave.exe', 'vivaldi.exe', 'opera.exe'):
                if path := pdf.shows(host.desktop.at(info).read()):
                    files.add(Path(path))
    else:
        system = host.addons.get('system')
        if not system or Path(name).name != name:
            raise Trouble('name one file in your usual folders')
        rows, total, behind = system.files.find(words=Path(name).stem, names_only=True)
        if behind or total > len(rows):
            raise Trouble('the file search is incomplete')
        files = {p for x, *_ in rows if (p := Path(x)).suffix.casefold() in SUFFIXES and name.casefold() in (p.stem.casefold(), p.name.casefold())}
    if len(files) != 1:
        raise Trouble('I need one matching local PDF, .eml, Excel or CSV file')
    path, = files
    if not paperwork.local_folder(path.parent) or path.is_symlink() or not (mark := tidy.file_mark(path)):
        raise Trouble('I need a local file, not a link')
    raw = pdf.raw(pdf.may(str(path)), 16 << 20)
    if tidy.file_mark(path) != mark:
        raise Trouble('the source file changed while I read it')
    return path, raw


def workbook(raw):
    from openpyxl import load_workbook
    with ZipFile(io.BytesIO(raw)) as z:
        if sum(x.file_size for x in z.infolist()) > 64 << 20:
            raise Trouble('that workbook is too large')
    book = load_workbook(io.BytesIO(raw), read_only=True, keep_links=False)
    try:
        if len(book.worksheets) != 1:
            raise Trouble('open just the sheet you want me to use')
        def cell(c):
            if c.data_type in ('f', 'e') or c.value is None:
                return ''
            if isinstance(c.value, datetime) and c.value.time().isoformat() != '00:00:00':
                return ''
            if isinstance(c.value, date):
                return c.value.strftime('%Y-%m-%d')
            if isinstance(c.value, int) and re.fullmatch('0+', c.number_format):
                return str(c.value).zfill(len(c.number_format))
            return str(c.value).strip()
        sheet = book.worksheets[0]
        if not sheet.max_row or sheet.max_row > 1000 or not sheet.max_column or sheet.max_column > 128:
            raise Trouble('use a smaller sheet with a heading row')
        return [[cell(c) for c in row] for row in sheet.rows]
    finally:
        book.close()


def open_sheet(host):
    def selected(app):
        if not hasattr(app, 'sheet'):
            return None
        box = app.marked()
        if not box or box[:2] == box[2:]:
            box = app.used()
        if box[2] - box[0] > 999 or box[3] - box[1] > 127:
            raise Trouble('mark a smaller table with its headings')
        return app.title(), app.values(box)

    office, g = host.addons.get('office'), host.addons.get('gdocs')
    choices = []
    if office:
        for info in host.desktop.windows():
            if gaming.closed(info['window_id']):
                continue
            window = host.desktop.at(info)
            if office.fits(window):
                if found := office.ask(window, selected, soft=True):
                    choices.append(found)
    if g and g.opened():
        b = host.addons.get('bulk')
        if not b:
            raise Trouble('turn on the part for lists to read a Google sheet')
        rows = b.table('sheet')
        if b.beyond_it:
            raise Trouble('there is more than one table on that sheet')
        choices.append((b.source, rows))
    if len(choices) != 1:
        raise Trouble('open just one source sheet')
    return choices[0]


def source(host, name):
    """Returns the source name and one set of labelled values per record."""
    if name.casefold() in ('open mail', 'open email', 'open message'):
        web = host.addons.get('mailweb')
        app = web and web.app.running()
        mail = app and app.open_mail()
        if not mail:
            raise Trouble('open one message in the mail app')
        title = 'mail: ' + words.shown(mail.subject)[:80]
        return title, [labelled(pairs(mail.text), title)]
    if name.casefold() in ('open spreadsheet', 'open sheet', 'sheet'):
        title, grid = open_sheet(host)
    else:
        path, raw = local(host, name)
        title, ext = path.name, path.suffix.casefold()
        from pypdf import PdfReader
        from pypdf.errors import PyPdfError
        try:
            if ext == '.pdf':
                doc = PdfReader(io.BytesIO(raw))
                if doc.is_encrypted or len(doc.pages) > 60:
                    raise Trouble('use an unlocked PDF of at most 60 pages')
                return title, [pdf_values(doc, title, host.terppilot.order)]
            if ext == '.eml':
                from email import policy
                from email.parser import BytesParser
                message = BytesParser(policy=policy.default).parsebytes(raw)
                return title, [mail_values(message, title, host.terppilot.order)]
            grid = workbook(raw) if ext == '.xlsx' else list(csv.reader(io.StringIO(raw.decode('utf-8-sig')), delimiter='\t' if ext == '.tsv' else ',', strict=True))
        except (ValueError, UnicodeError, KeyError, csv.Error, BadZipFile, PyPdfError) as e:
            raise Trouble('I could not read that document') from e
    if len(grid) < 2 or len(grid) > 1000 or any(len(row) != len(grid[0]) for row in grid):
        raise Trouble('I need one table with headings and complete rows')
    if len(grid[0]) == 2 and key(grid[0][0]) in ('field', 'label') and key(grid[0][1]) == 'value':
        return title, [labelled(grid[1:], title)]
    # A trailing note isn't another person. Never select a row by how complete it looks.
    if len(grid) > 2:
        columns = [i for i, h in enumerate(grid[0]) if key(h) not in ('notes', 'note', 'comment', 'comments')]
        while columns and len(grid) > 2 and not any(str(grid[-1][i]).strip() for i in columns):
            grid.pop()
    return title, [labelled(zip(grid[0], row), f'{title}, row {n}') for n, row in enumerate(grid[1:], 2)]


def identity(form):
    import rowbook
    w = form.window
    if form.page and not getattr(w, 'url', ''):
        return ''
    return rowbook.where(w, form.page, [f.kind + ' ' + f.name for f in form.all], '') + (w.url if form.page else getattr(w, 'title', ''))


def read(host):
    """Absence means off. No fallback to clear text or to a previous session's cache."""
    if not getattr(host, 'data', None) or (raw := pc.bytes_of(Path(host.data) / PRIVATE)) is None:
        return None
    import agenda
    try:
        return json.loads(agenda.locked(raw, back=True))
    except (ValueError, OSError) as e:
        raise Trouble('Windows could not open your saved forms') from e


def save(host, records):
    import agenda
    try:
        pc.keep(Path(host.data) / PRIVATE, agenda.locked(json.dumps(records).encode()))
    except OSError as e:
        raise Trouble('Windows could not save your form values') from e


def forget(host, since=None):
    with LOCK:
        if not since:
            try:
                (Path(host.data) / PRIVATE).unlink(missing_ok=True)
            except OSError as e:
                raise Trouble('Windows would not remove your saved forms') from e
        elif records := read(host):
            save(host, {k: v for k, v in records.items() if v[0] < since})


def previous(host, identity):
    if not identity or sent.BOOK.here():
        return {}
    with LOCK:
        return (read(host) or {}).get(identity, [0, {}])[1]


def remember(host, identity, entries):
    if not entries or not identity or sent.BOOK.here():
        return
    with LOCK:
        if (records := read(host)) is not None:
            records[identity] = time.time(), entries
            if len(records) > 100:
                del records[min(records, key=lambda k: records[k][0])]
            save(host, records)
