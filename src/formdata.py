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
import tidy
import words
from pc import Trouble


PERSONAL = re.compile(r"(?i)\b(?:id(?:number)?|identification|identity|passport|ssn|social security|national insurance|taxpayer|tin|ein|(?:driver'?s?|driving) licen[cs]e|account (?:no|number)|iban|routing number|signature|sign here|signed by|signatory|i (?:hereby )?(?:declare|certify|attest)|cv[cv]2?|pin|password|passcode|card ?(?:no|num(?:ber)?)|cc ?(?:exp|num(?:ber)?|csc))\b")
PRIVATE = 'form-values.bin'
LOCK = threading.RLock()
LABEL = r"[\w][\w .'’&/#()\-]{0,78}?"
SEPARATOR = r"\s*(?::|\bis\s+)\s*"
FIRST = re.compile(rf"({LABEL}){SEPARATOR}(.*)", re.I)
SUFFIXES = {'.csv', '.tsv', '.xlsx', '.eml', '.pdf'}
COUNTRIES = {name.casefold(): names[0] for names in [('United States', 'United States of America', 'USA', 'US', 'U.S.A.'), ('United Kingdom', 'UK', 'GB', 'Great Britain'), ('Germany', 'DE', 'Deutschland'), ('New Zealand', 'NZ'), ('France', 'FR'), ('Canada', 'CA'), ('Australia', 'AU'), ('India', 'IN'), ('Chile', 'CL')] for name in names}


def personal(row, name=''):
    text = ' '.join(str(x or '') for x in (name, row.get('label'), row.get('hint'), row.get('automation_id')))
    text = re.sub(r'(?<=[a-z])(?=[A-Z])|[_-]', ' ', text)
    return bool(row.get('is_password') or PERSONAL.search(text) or privacy.BOX.search(text))


def key(label):
    from formfill import like
    k = like(label)
    return 'name' if k == 'full name' else k


def pairs(text, spoken=False):
    lines = re.split(rf'(?:\s*;\s*|\s*,\s*|\s+and\s+)(?={LABEL}{SEPARATOR})', text, flags=re.I) if spoken else text.splitlines()
    return [(m[1].strip(), m[2].strip()) for line in lines if (m := FIRST.fullmatch(line.strip()))]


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
        if not text or len(text) > 240 or not text.isprintable() or private_value(text) or LONG.search(text) or re.search(r'(?i)^[=@]|\b(?:unknown|missing|unreadable|n/a|none|not applicable|unsure|or)\b|[?;\ufffd]', text):
            text = ''
        if k in out and out[k][0] != text:
            text = ''
        out[k] = text, source
    return out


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
    elif 'phone' in k.split():
        text = re.sub(r'[() .-]', '', shape(text, f))
        if not re.fullmatch(r'\+?\d{5,15}', text):
            return ''
    elif 'email' in k.split():
        text = shape(text, f)
        if not re.fullmatch(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+', text):
            return ''
    elif f.row['role'] in ('Spinner', 'Slider') or re.search(r'\b(?:quantity|qty|amount|total|price|hours|rating|age)\b', k):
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
                return title, [labelled((pair for page in doc.pages for pair in pairs(page.extract_text())), title)]
            if ext == '.eml':
                from email import policy
                from email.parser import BytesParser
                text = BytesParser(policy=policy.default).parsebytes(raw).get_body(('plain',))
                if not text:
                    raise Trouble('that message needs a plain-text body')
                return title, [labelled(pairs(text.get_content()), title)]
            grid = workbook(raw) if ext == '.xlsx' else list(csv.reader(io.StringIO(raw.decode('utf-8-sig')), delimiter='\t' if ext == '.tsv' else ',', strict=True))
        except (ValueError, UnicodeError, KeyError, csv.Error, BadZipFile, PyPdfError) as e:
            raise Trouble('I could not read that document') from e
    if len(grid) < 2 or len(grid) > 1000 or any(len(row) != len(grid[0]) for row in grid):
        raise Trouble('I need one table with headings and complete rows')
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
