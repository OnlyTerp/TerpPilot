"""Chores with documents selected together in Explorer. Only printed, labelled facts count.

A file, even one that gives orders, is never a source of steps, paths or approvals.
The list on the card is made from the same rows, pages or names as the file operation.
"""
from collections import Counter, defaultdict
import ctypes
from datetime import date, datetime, timedelta
import io
import os
from pathlib import Path
import re

import privacy
import reflex
import tidy
import words
from pc import Trouble
import small
from wordsense import Brief, Meaning, match

NUMBERS = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty'.split()
NUMBER = rf"(?:[0-9]{{1,4}}|{'|'.join(NUMBERS)})"
THE = r'(?:(?:this|that|these|those|the|my|selected|marked|all|of) )*'
BILL = r'(?:(?:saved|scanned|marked|selected|pdf|email|mail|attached) )*(?:invoices?|bills?|receipts?)(?: pdfs?| details| data| files?| pictures?| photos?| scans?| attachments?)?'
BILLS = rf'(?:{THE}(?:(?P<count>{NUMBER}) )?{BILL}(?: and {THE}{BILL})?(?: (?:from|in) (?:this|the|my) (?:folder|selection))?)'
SHEET = rf'{THE}(?:(?:a|an) )?(?:new )?(?:excel )?(?:sheet|spreadsheet|workbook|excel|csv|one)'
IMPORT = re.compile(rf'(?:put|get|add|log|copy|import|enter|transfer|take|turn|convert|organize|compile|list|collect|combine|summarize|move|export|dump|save) (?:the (?:data|details) (?:of|from) )?{BILLS}(?: and (?:put|enter) them)? (?:in|into|in to|to|onto|as|on) {SHEET}')
MAKE = re.compile(rf'(?:make|build|create|prepare|generate|give me|set up|put together|start|produce)(?: me)? {SHEET} (?:from|for|of|with|listing|using|out of|containing) {BILLS}')
MONTHS = 'january february march april may june july august september october november december'.split()
DOCUMENT = r'invoices?|bills?|receipts?'
SELECTION = ("all of the my our these those ones this that them selected highlighted marked files selection folder currently current here "
             "pdf pdfs attached documents pictures scans photos images in from on out among for me i you please can could would just go through "
             "look at and file explorer right now are got have i've picked")
ROWS = Meaning('rows', 'make a sheet of the receipts', 'put the invoices in a spreadsheet',
               make=r'put|get|add|log|copy|import|enter|transfer|take|turn|convert|organize|compile|list|collect|combine|summarize|export|dump|save|make|build|create|prepare|generate|give|set|start|produce|pull|gather|extract|populate',
               bills=DOCUMENT, sheet=r'sheet|spreadsheet|workbook|excel|table',
               ignore=SELECTION + " a an new fresh into with to up together single as onto details data information info using want need containing each row per everything its it listing date dates vendor vendors amount amounts supplier suppliers total totals numbers number columns column tax net currency due receipt's invoice's")
UNPAID = Meaning('unpaid', 'which invoices are unpaid', 'which of these is not paid yet',
                 bills=DOCUMENT + r'|these|those|ones',
                 due=r"unpaid|outstanding|unsettled|pending payment|(?:not|never|haven't|hasn't|isn't|aren't|weren't|didn't)(?: yet| been| already| still| got)* (?:paid|pay|settled)|needs? (?:payment|paying|to pay|to be paid)|(?:left|yet|have) to pay|still open|owe",
                 ignore=SELECTION + " show list find tell give identify check which what is has we do did been yet still remain remains need needs to be were any there left owing money balance payments payment with pick only off if see whether let know report get pull up waiting being point")
SPEND = Meaning('spend', 'total my software spending',
                amount=r"how much|spent|spend|spending|pay|paid|costs?|expenses?|charges|total|sum|add up|outlay|purchases|bills?|expenditure|went",
                omit=r'invoices?|receipts?',
                ignore=SELECTION + " what's whats what was were did we is tell give show amount during month calculate add up tally break down altogether exactly back about overall come to toward towards figure number across money find check",
                reject=r"^(?:pay|buy)\b|\b(?:and|please|you) pay\b")
SINGLE = re.compile(r'\b(?:invoice|bill|receipt)\b(?! (?:selection|files|pdfs|details|data|pictures|photos|scans|attachments)\b)')
COUNTED = re.compile(rf'\b({NUMBER}) (?=(?:selected |marked |highlighted )?{DOCUMENT}\b)')
PERIOD = re.compile(r"\b(" + '|'.join(MONTHS) + r")(?:'s)?\b")
YEAR = re.compile(r'\b(?:19|20)\d\d\b')
REMOTE = ' using the brain for scans'
LOCAL = ' on this pc only'
FORM = rf'{THE}(?:pdf )?form'
SOURCE = rf'{THE}(?:pdf|invoice|document)'
FILL = re.compile(rf'(?:(?:fill(?: out| in)?|populate) {FORM} (?:from|using|with) {SOURCE}|use {SOURCE} to fill(?: out| in)? {FORM}|copy the details from {SOURCE} into {FORM})')
PART = r'(?:(?:invoice )?date|(?:client|customer|vendor|supplier)(?: name)?)'
RENAME = re.compile(rf'(?:re)?name {THE}(?:one |files? |pdfs? |invoices? )?(?:by|using) ({PART}) (?:and |then )?({PART})')
MERGE = re.compile(rf'(?:merge|join|combine|put) {THE}pdfs?(?: files)?(?: together| into one(?: pdf)?)?(?: (?:and )?(?:leave out|leave|skip|omit|except|without|excluding) page ({NUMBER})(?: out)?(?: no (?:page )?({NUMBER}))?)?')


def number(value):
    return int(value) if value.isdecimal() else NUMBERS.index(value)


def request(text):
    text = reflex.plain(reflex.smooth(text)).replace('p d f', 'pdf')
    text = text.removesuffix(REMOTE).removesuffix(LOCAL)
    if m := IMPORT.fullmatch(text) or MAKE.fullmatch(text):
        count = number(m['count']) if m['count'] else 1 if SINGLE.search(text) else None
        kind = '.csv' if ' csv' in text else '.xlsx' if re.search(r' (?:workbook|excel)\b', text) else None
        return 'rows', (count, kind)
    # Keep the numeric slots literal. An unbound count, a second period or
    # e.g. "only subscriptions" must not widen a selection or a total.
    if 'software' in text:
        months, years = PERIOD.findall(text), YEAR.findall(text)
        if len(months) == 1 and len(years) <= 1 and match(PERIOD.sub('', YEAR.sub('', text)), (SPEND,)):
            return 'spend', (MONTHS.index(months[0]) + 1, int(years[0]) if years else None)
    counted = COUNTED.search(text)
    scope = text[:counted.start()] + text[counted.end():] if counted else text
    if match(scope, (ROWS,)):
        if counted and len(re.findall(rf'\b{DOCUMENT}\b', scope)) != 1:
            return
        count = number(counted[1]) if counted else 1 if SINGLE.search(scope) else None
        return 'rows', (count, '.xlsx' if re.search(r'\b(?:workbook|excel)\b', text) else None)
    if match(text, (UNPAID,)):
        return 'unpaid', None
    if FILL.fullmatch(text):
        return 'form', None
    if m := RENAME.fullmatch(text):
        fields = tuple(field(x) for x in m.groups())
        if 'date' in fields and len(set(fields)) == 2:
            return 'names', (fields, bool(re.search(r'\b(?:this|that|one|file|invoice|pdf)\b', text.split(' by ')[0].split(' using ')[0])))
    if m := MERGE.fullmatch(text):
        omit = m[2] or m[1]
        return 'merge', [number(omit)] if omit else []


BRIEF = Brief(
    'Documents he marked in File Explorer: PDFs, invoices, receipts and photos of them.',
    (dict(do='chore', act='paperwork', job='rows'), 'A new sheet from these invoices or files. With a saved sheet marked too, it adds them there'),
    (dict(do='chore', act='paperwork', job='unpaid'), 'Which of them is still open, what do I owe'),
    (dict(do='chore', act='paperwork', job='spend', month='November'), 'What did software cost me in November, what went to programs and licenses'),
    (dict(do='chore', act='paperwork', job='merge', skip=[2, -1]), 'One PDF out of these, without page two and the last one'),
    (dict(do='chore', act='paperwork', job='names', by=['customer', 'date']), 'Name them by customer and date. "vendor" too; the order he said last'),
    (dict(do='chore', act='paperwork', job='form'), 'Fill in the marked PDF form from the other PDF'),
    fields='It finds the marked files, reads what is in them and shows him the plan: never ask which files, never open them. month: the one he said, "year" only if he said it.',
    isnt='looking at names in the folder (page), and it never pays or sends anything.',
    front=lambda host, window: 'now' if str(getattr(window, 'app', '')).casefold() == 'explorer.exe' else False,
    words='bill receipt document spreadsheet workbook excel table money paid pay owe owing outstanding due settled balance spend spent expense cost total subscription software license sum')
SOFTWARE = re.compile(r'(?i)\b(?:software|saas|apps?|programs?|licen[cs]es?|digital tools|dev(?:eloper)? tools)\b')
OWING = re.compile(r"(?i)\b(?:un ?paid|paid|pay(?:ing|ment|ments|able)?|owe[ds]?|owing|outstanding|due|open|unsettled|settled?|pending|balance|overdue|missing|cleared|covered)\b")


def written(step, said=''):
    """The same from the planner, for words that no rule here knows. It picks the operation; the files stay those he marked, and the card shows all of it before."""
    listed = lambda x: x if isinstance(x, list) else [] if x in (None, '') else [x]
    job, text = str(step.get('job') or '').casefold(), reflex.plain(reflex.smooth(said))
    if job == 'rows':
        # A number he said has to be the number of files, and a kind of file the kind.
        counted = COUNTED.search(text)
        return 'rows', (number(counted[1]) if counted else None, '.csv' if re.search(r'\bcsv\b', text) else '.xlsx' if re.search(r'\b(?:workbook|excel)\b', text) else None)
    if job == 'unpaid':
        if not OWING.search(text):
            raise Trouble('he did not ask what is paid')
        return 'unpaid', None
    if job == 'spend':
        if not SOFTWARE.search(text):
            raise Trouble('only software can be added up, and he did not say software')
        months, years = list(dict.fromkeys(PERIOD.findall(text))), dict.fromkeys(YEAR.findall(text))
        if not months and (near := re.search(r'\b(this|last) month\b', text)):
            day = date.today().replace(day=1) - timedelta(days=near[1] == 'last')
            return 'spend', (day.month, day.year)
        if not months:
            raise small.Which('Which month?')
        month, year = str(step.get('month') or months[0]).casefold(), str(step.get('year') or next(iter(years), ''))
        if len(months) > 1 or len(years) > 1 or month != months[0] or year and year not in years:
            raise Trouble(f'one month at a time, and the one he said: {" and ".join(months)}')
        return 'spend', (MONTHS.index(month) + 1, int(year) if year else None)
    if job == 'form':
        return 'form', None
    if job == 'names':
        fields = tuple(field(str(x)) for x in listed(step.get('by')))
        if len(fields) == 2 and len(set(fields)) == 2 and set(fields) <= {'date', 'customer', 'vendor'} and 'date' in fields:
            return 'names', (fields, False)
        raise Trouble('"by" takes "date" and one of "customer" and "vendor", in his order')
    if job == 'merge':
        try:
            return 'merge', [int(x) for x in listed(step.get('skip'))]
        except (TypeError, ValueError):
            raise Trouble('"skip" takes page numbers of the joined PDF, -1 for the last') from None
    raise Trouble('"job" is "rows", "unpaid", "spend", "merge", "names" or "form"')


LABELS = {
    'invoice': 'invoice|invoice no|invoice number|invoice id|invoice #|invoice num|inv no|inv #|receipt number|receipt no|bill number',
    'customer': 'customer|customer name|client|client name|bill to|billed to',
    'vendor': 'vendor|vendor name|supplier|supplier name',
    'date': 'date|invoice date|date issued|issue date|receipt date|bill date',
    'due date': 'due date|payment due date', 'total': 'total|invoice total|grand total|total amount|total incl tax',
    'balance': 'amount due|balance due|total due', 'subtotal': 'subtotal|sub total|net amount',
    'tax': 'tax|sales tax|tax amount', 'vat': 'vat|vat amount', 'currency': 'currency',
    'name': 'name|full name', 'first name': 'first name|given name', 'last name': 'last name|surname|family name',
    'address': 'address|street address', 'city': 'city', 'state': 'state', 'zip': 'zip|zip code|postal code|postcode',
    'email': 'email|e-mail|email address|e-mail address', 'phone': 'phone|phone number|telephone',
    'company': 'company|company name', 'order': 'po number|purchase order|order number|po #',
}
ALIASES = {name: key for key, names in LABELS.items() for name in names.split('|')}
LABEL = re.compile(r'([\w #.-]{1,40}?)\s*[:：]\s*(.*)')
BARE = re.compile(r'(invoice #|invoice no\.?|invoice number|invoice date|grand total|total|subtotal|amount due|tax|customer name|vendor name)\s+(.+)', re.I)


def field(label):
    return ALIASES.get(' '.join(label.replace('_', ' ').casefold().strip(' .:').split()))


def value(key, text):
    if not text or len(text) > 120 or words.shown(text) != text or privacy.secret(text) or not text.isprintable() or text.startswith(('=', '+', '-', '@')) or re.search(r'(?i)_x[0-9a-f]{4}_', text):
        return None
    if ':' in text or '\ufffd' in text or re.search(r'(?i)\b(?:unknown|missing|unreadable|n/a|none|not applicable)\b|\?', text):
        return None
    if key in ('date', 'due date'):
        # 03/04 does not give us the right to pick March or April.
        for pattern in ('%Y-%m-%d', '%Y/%m/%d', '%B %d, %Y', '%b %d, %Y', '%d %B %Y', '%d %b %Y', '%d-%b-%Y'):
            try:
                return datetime.strptime(text, pattern).date().isoformat()
            except ValueError:
                pass
        if m := re.fullmatch(r'(\d\d?)[/.](\d\d?)[/.](\d{4})', text):
            a, b, year = map(int, m.groups())
            if a == b or max(a, b) > 12:
                try:
                    return date(year, min(a, b), max(a, b)).isoformat()
                except ValueError:
                    pass
        return None
    if key in ('total', 'balance', 'subtotal', 'tax', 'vat'):
        if not re.fullmatch(r'(?:[$€£]|[A-Z]{3} )?\s*(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]{2})?(?: [A-Z]{3})?', text):
            return None
    elif key in ('invoice', 'order') and not re.fullmatch(r'[\w./#-]+', text):
        return None
    return text


def facts(reader):
    """Contradictory aliases or a second, malformed occurrence disqualify a field too."""
    found = defaultdict(set)
    for page in reader.pages:
        for line in page.extract_text().splitlines():
            m = LABEL.fullmatch(line.strip()) or BARE.fullmatch(line.strip())
            if m and (key := field(m[1])):
                found[key].add(value(key, m[2].strip()))
    if len(found['invoice']) > 1:
        raise Trouble('conflicting invoice numbers')
    return {k: next(iter(v)) for k, v in found.items() if len(v) == 1 and None not in v}


def local_folder(folder):
    return bool(folder and re.match(r'^[a-z]:[\\/]', str(folder), re.I) and ctypes.windll.kernel32.GetDriveTypeW(folder.anchor) in (2, 3) and folder.resolve() == folder)


class Batch:
    def __init__(self, chores, selected, folder, *, invoices_only=False):
        from chores import in_order
        self.chores, self.host = chores, chores.host
        self.files, self.pdf = (self.host.addons.get(k) for k in ('system', 'pdfform'))
        if not self.files or not self.pdf:
            raise Trouble('I need Files and PDF forms switched on to work on the selected documents')
        if not local_folder(folder) or not selected:
            raise Trouble('select the files together in one local folder in File Explorer')
        if invoices_only and len(selected) == 1 and selected[0].parent == folder and selected[0].is_dir():
            import invoices
            from itertools import islice
            folder = selected[0]
            if not local_folder(folder):
                raise Trouble('select a local folder, not a shortcut')
            self.pdf.may(str(folder))
            selected = list(islice((p for p in folder.iterdir() if p.suffix.lower() in invoices.SOURCES), 121))
            if not selected or len(selected) > 120:
                raise Trouble('select a folder containing 1 to 120 invoices')
        limit = 120 if invoices_only else 100
        if len(selected) > limit + 1 or len(set(selected)) != len(selected) or any(p.parent != folder or words.shown(p.name) != p.name or not p.name.isprintable() for p in selected):
            raise Trouble(f'select up to {limit} documents with plain names in the same folder')
        self.folder, self.marks, self.bad = folder, {}, []
        self.paths = in_order(selected)
        self.docs = [p for p in self.paths if p.suffix.casefold() == '.pdf']
        if not invoices_only and len(self.docs) > 100:
            raise Trouble('select up to 100 PDFs at a time')

    def check(self):
        if self.chores.halt:
            raise Trouble('stopped, so I changed nothing')
        self.host.terppilot.check()

    def read(self, path):
        from pdfform import digest
        self.check()
        self.pdf.may(str(path))
        mark = tidy.file_mark(path)
        if not mark or not mark[3] or mark[0] > 16 << 20 or sum(m[0][0] for m in self.marks.values()) + mark[0] > 64 << 20:
            raise Trouble('not a local file or too large')
        raw = self.pdf.raw(str(path))
        self.marks[path] = mark, digest(raw)
        return raw

    def unchanged(self):
        from pdfform import digest
        for p, (mark, seen) in self.marks.items():
            self.check()
            if tidy.file_mark(p) != mark or digest(self.pdf.raw(str(p))) != seen:
                raise Trouble('a selected file changed, so I left everything alone')
        self.check()

    def approve(self, what, lines):
        self.check()
        self.files.file_plan(what, [str(self.folder), *lines, *self.bad], 'changed')
        self.unchanged()

    def reader(self, raw):
        import pypdf
        reader = pypdf.PdfReader(io.BytesIO(raw))
        if reader.is_encrypted or not 0 < len(reader.pages) <= 200:
            raise Trouble('locked, empty or too many pages')
        return reader

    def records(self, keys):
        from pypdf.errors import PyPdfError
        for path in self.docs:
            try:
                row = facts(self.reader(self.read(path)))
                missing = [key for key in keys if key not in row]
                if missing:
                    raise Trouble('missing or unclear ' + ', '.join(missing))
            except (PyPdfError, ValueError, TypeError, KeyError, IndexError, OverflowError, RecursionError, OSError):
                self.bad.append(f'{path.name}: unreadable PDF')
            except Trouble as e:
                self.bad.append(f'{path.name}: {e}')
            else:
                yield path, row

    def run(self, work, step):
        action, option = work
        if action in ('rows', 'spend', 'unpaid'):
            return self.invoices(action, option)
        if not self.docs or self.paths != self.docs:
            raise Trouble('select the PDFs only in Explorer')
        if action == 'names':
            result = self.names(step, *option)
        elif action == 'form':
            result = self.form()
        else:
            result = self.merge(option)
        return result + (' Left out: ' + '; '.join(self.bad) + '.' if self.bad else '') + ' Say undo to put it back.'

    def invoices(self, action, option):
        import invoices
        inputs = [p for p in self.paths if p.suffix.lower() in invoices.SOURCES]
        if not 1 <= len(inputs) <= 120:
            raise Trouble('select 1 to 120 invoice PDFs or receipt pictures')
        text = reflex.plain(reflex.smooth(self.host.said))
        # Never infer permission from a planner step. An explicit local restriction wins.
        remote = (text.endswith(REMOTE) and LOCAL not in text and bool(request(self.host.said))
                  and re.search(r'\busing the brain for scans[.!? ]*$', self.host.order or '', re.I))
        if action == 'rows':
            count, kind = option
            if count is not None and count != len(inputs):
                raise Trouble(f'you asked for {count} but selected {len(inputs)} documents. Select the exact set')
            if len(inputs) != len(self.paths):
                return self.rows(inputs, kind, remote) + (' Left out: ' + '; '.join(self.bad) + '.' if self.bad else '') + ' Say undo to put it back.'
            if kind == '.csv' or re.search(r'\b(?:this|that|my|the) (?:excel )?(?:sheet|spreadsheet|workbook|one)\b', text):
                raise Trouble('select the saved register too, or ask for a new sheet')
        elif len(inputs) != len(self.paths):
            raise Trouble('select just invoice PDFs and receipt pictures')
        bills = invoices.read(self, inputs, remote)
        self.check()
        if action == 'rows':
            return invoices.create(self, bills) + invoices.warnings(bills) + ' Say undo to put it back.'
        self.unchanged()
        return invoices.answer(bills, action, option) + invoices.warnings(bills)

    def rows(self, inputs, kind, remote):
        import invoices
        import register
        targets = [p for p in self.paths if p not in inputs]
        if len(targets) != 1 or targets[0].suffix.casefold() not in ('.csv', '.xlsx'):
            raise Trouble('select one saved CSV or Excel register together with the invoices')
        target = targets[0]
        if kind and target.suffix.casefold() != kind:
            raise Trouble('select the ' + ('Excel workbook' if kind == '.xlsx' else 'CSV') + ' you asked for')
        if target.stat().st_nlink != 1:
            raise Trouble('that register has other links. Select a plain file')
        sheet = register.Register(target, self.read(target))
        head = sheet.rows[0]
        keys = [invoices.heading(h) for h in head]
        if not all(keys) or len(set(keys)) != len(keys) or any(words.shown(x) != x for x in head):
            raise Trouble('unclear or repeated heading. Use labels like Invoice number, Customer, Date and Total')
        rows, plan = [], []
        bills = invoices.read(self, inputs, remote)
        if 'currency' not in keys and len({b.data['currency'] for b in bills if 'currency' in b.data}) > 1:
            raise Trouble('the invoices use several currencies. Add a Currency column or ask for a new sheet')
        records = []
        for bill in bills:
            row = {k: str(v) for k, v in bill.data.items()}
            row['source'] = bill.path.as_uri()
            row['check'] = '; '.join(bill.issues) or 'OK'
            missing = [k for k in keys if k not in row]
            if bill.mismatch() or bill.duplicate or missing:
                self.bad.append(f'{bill.path.name}: ' + ('; '.join(bill.issues) or 'missing or unclear ' + ', '.join(missing)))
            else:
                records.append((bill.path, row))
        ids = Counter(b.data['invoice'].casefold() for b in bills if 'invoice' in b.data)
        if 'invoice' in keys:
            at = keys.index('invoice')
            ids.update(r[at].strip().casefold() for r in sheet.rows[1:] if at < len(r))
        seen = {tuple(r) for r in sheet.rows[1:]}
        for path, row in records:
            values = tuple(row[k] for k in keys)
            if ids[row.get('invoice', '').casefold()] > 1 or values in seen:
                self.bad.append(f'{path.name}: possible duplicate')
                continue
            seen.add(values)
            rows.append(list(values))
            plan.append(f'{path.name} to row {len(sheet.rows)+len(rows)}: ' + ' | '.join(values))
        if not rows:
            raise Trouble('no clear new rows. ' + '; '.join(self.bad))
        raw = sheet.appended(rows)
        caution = invoices.warnings(bills)
        self.approve(f'Append {len(rows)} rows to {target.name}', [' | '.join(head), *plan, *([caution] if caution else [])])
        register.save(self.host, sheet, raw, self.unchanged)
        self.files.files.dirty.add(str(self.folder))
        return f'Added and checked {len(rows)} rows in {target.name}.' + caution

    def names(self, step, keys, singular):
        if singular and len(self.docs) != 1:
            raise Trouble('select just one PDF to rename')
        possible = {}
        for p, row in self.records(keys):
            name = ' - '.join(row[k] for k in keys)
            if re.search(r'[<>:"/\\|?*]', name) or tidy.reserved(name) or name.endswith('.'):
                self.bad.append(f'{p.name}: not a safe file name')
                continue
            possible[p] = self.folder / (name + p.suffix)
        counts, pairs, ids = Counter(possible.values()), [], {}
        for p, dest in possible.items():
            if counts[dest] > 1 or os.path.lexists(dest):
                self.bad.append(f'{p.name}: name already in use')
            else:
                pairs.append((str(p), str(dest)))
                ids[str(dest)] = list(self.marks[p][0][2:4])
        if not pairs:
            raise Trouble('no clear new names. ' + '; '.join(self.bad))
        self.files.rename(step, pairs, extra=[str(self.folder), *self.bad], check=self.unchanged, ids=ids)
        if any(tidy.file_mark(b) != self.marks[Path(a)][0] for a, b in pairs):
            raise Trouble('I could not verify the new names. Check the folder before trying again')
        return f'Renamed {len(pairs)} files.'

    def copy(self, name, raw, plan):
        from chores import write
        dest = tidy.free(str(self.folder / name))
        self.approve(f'Make PDF {Path(dest).name}', plan)
        write(dest, lambda f: f.write(raw))
        self.chores.ready([dest], 'the PDF', batch=True)
        if Path(dest).read_bytes() != raw:
            raise Trouble('I could not verify the new PDF. Check it before trying again')
        return Path(dest).name

    def form(self):
        from pdfform import AGREE, Copy, Closed, Tight
        from pypdf.errors import PyPdfError
        if len(self.docs) != 2:
            raise Trouble('select one blank PDF form and one PDF with the details')
        try:
            opened = [(p, self.read(p)) for p in self.docs]
            forms = [(p, raw) for p, raw in opened if self.reader(raw).get_fields()]
            if len(forms) != 1:
                raise Trouble('I need exactly one fillable PDF and one printed PDF')
            target, raw = forms[0]
            source, paper = next(x for x in opened if x[0] != target)
            row = facts(self.reader(paper))
            form = self.pdf.read(Copy(raw, str(self.folder), target.stem))
            answers, plan = {}, [f'From {source.name} into a copy of {target.name}']
            for n, b in enumerate(form.blanks, 1):
                if b.has:
                    continue
                key = field(b.label)
                labels = {field(x) for x in (b.name, b.near, b.tip)} - {None}
                if b.shut or b.sign or b.kind != 'text' or AGREE.search(b.label) or len(labels) > 1 or key not in row or b.most and len(row[key]) > b.most:
                    self.bad.append(f'{b.label or n}: not a clear empty text field')
                    continue
                answers[n] = row[key]
                plan.append(f'{b.label}: {row[key]}')
            if not answers:
                raise Trouble('no certain matches. ' + '; '.join(self.bad))
            raw = form.write(answers)
            self.pdf.proof(form, raw, answers)
        except (Closed, Tight) as e:
            raise Trouble(f'no form saved: {e}') from e
        except (PyPdfError, ValueError, TypeError, KeyError, IndexError, OverflowError, RecursionError) as e:
            raise Trouble('I could not read both PDFs. Check for a damaged file') from e
        name = self.copy(target.stem + ' (filled).pdf', raw, plan)
        return f'Filled and checked {len(answers)} fields in {name}.'

    def merge(self, skip):
        import pypdf
        out, plan, readers, n = pypdf.PdfWriter(), [], [], 0
        try:
            for path in self.docs:
                reader = self.reader(self.read(path))
                if reader.get_fields() or '/Perms' in reader.root_object:
                    raise Trouble('I cannot join signed or fillable PDFs without risking their contents')
                readers.append((path, reader))
            total = sum(len(reader.pages) for _, reader in readers)
            left = {total if x == -1 else x for x in skip}
            if not all(1 <= x <= total for x in left) or len(left) == total:
                raise Trouble('that page is outside the combined document or would leave no pages')
            for path, reader in readers:
                start = n + 1
                for page in reader.pages:
                    self.check()
                    n += 1
                    if n not in left:
                        if page.get('/Annots') and page['/Annots']:
                            raise Trouble('a page has annotations or links. Use plain PDFs to keep the result unambiguous')
                        out.add_page(page, excluded_keys=('/AA',))
                its = [str(x - start + 1) for x in sorted(left) if start <= x <= n]
                plan.append(f'{path.name}: pages {start} to {n}' + (f", skip its page{'s' * (len(its) > 1)} {', '.join(its)}" if its else ''))
            buf = io.BytesIO()
            out.write(buf)
            raw = buf.getvalue()
            if len(pypdf.PdfReader(io.BytesIO(raw)).pages) != len(out.pages):
                raise Trouble('the page count changed, so I saved nothing')
        except (pypdf.errors.PyPdfError, ValueError, IndexError, KeyError, TypeError, RecursionError) as e:
            raise Trouble('I could not join the selected PDFs. Check for a damaged file') from e
        if left:
            plan.insert(0, f"Leave out page{'s' * (len(left) > 1)} {', '.join(map(str, sorted(left)))} of the combined PDF")
        name = self.copy('Combined.pdf', raw, plan)
        return f'Made {name} with {len(out.pages)} pages.'
