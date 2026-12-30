"""Append to a plain invoice register. No Office process, formulas or conversions of IDs to numbers."""
import csv
import ctypes
import io
import os
import re
import tempfile
from xml.etree.ElementTree import ParseError
from xml.sax.saxutils import escape
from zipfile import ZipFile, BadZipFile

import pc
import tidy
import undo
from pc import Trouble


class Register:
    def __init__(self, path, raw):
        self.path, self.raw = path, raw
        self.xml = None
        try:
            if path.suffix.casefold() == '.csv':
                self.rows = list(csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline=''), strict=True))
            else:
                self.excel()
        except (BadZipFile, ParseError, csv.Error, ValueError, KeyError, IndexError, StopIteration, OSError, OverflowError) as e:
            raise Trouble('I could not read the register. Select a UTF-8 CSV or a plain Excel sheet') from e
        if not self.rows or not 1 <= len(self.rows[0]) <= 26 or any(len(r) > len(self.rows[0]) for r in self.rows):
            raise Trouble('use a plain register with one heading above each column in the first row')

    def excel(self):
        import papers
        try:
            with ZipFile(io.BytesIO(self.raw)) as z:
                self.sheet(z, papers)
        except papers.Unread as e:
            raise Trouble('I could not read the register: ' + str(e)) from e

    def sheet(self, z, papers):
        names = z.namelist()
        if len(set(names)) != len(names) or any(n.startswith('_xmlsignatures/') or n.endswith('.bin') for n in names) or sum(i.file_size for i in z.infolist()) > 32 << 20:
            raise Trouble('use a small, unsigned workbook without macros')
        book = papers.part(z, 'xl/workbook.xml')
        tabs = [x for x in book.iter() if papers.tag(x) == 'sheet']
        # Excel writers can include an empty <workbookProtection/> even in a new workbook.
        protected = any(papers.tag(x) == 'workbookProtection' and x.attrib for x in book)
        if len(tabs) != 1 or tabs[0].get('state', 'visible') != 'visible' or protected:
            raise Trouble('select a workbook with one visible, unprotected sheet')
        _, self.part, rows = next(papers.worksheets(z))
        self.xml = z.read(self.part)
        sheet = papers.part(z, self.part)
        # Insert only new rows. Do not re-serialize existing styles, namespaces or sibling parts.
        if self.xml.count(b'</sheetData>') != 1 or any(papers.tag(x) in ('sheetProtection', 'tableParts', 'mergeCells', 'autoFilter', 'f') for x in sheet.iter()):
            raise Trouble('use a plain register without protection, tables, merges, filters or formulas')
        self.rows = []
        for i, cells in rows:
            if i != len(self.rows) + 1 or not any(cells):
                raise Trouble('the register has gaps. Use a single block starting on row one')
            self.rows.append(cells)

    def appended(self, rows):
        if self.xml is None:
            out = io.StringIO(newline='')
            end = '\r\n' if b'\r\n' in self.raw else '\n'
            if not self.raw.endswith((b'\r', b'\n')):
                out.write(end)
            csv.writer(out, lineterminator=end).writerows(rows)
            raw = self.raw + out.getvalue().encode('utf-8')
        else:
            lines = []
            for n, row in enumerate(rows, len(self.rows) + 1):
                if n > 1048576:
                    raise Trouble('there is no more room on this sheet')
                cells = ''.join(f'<c r="{chr(65+i)}{n}" t="inlineStr"><is><t>{escape(value)}</t></is></c>' for i, value in enumerate(row))
                lines.append(f'<row r="{n}">{cells}</row>')
            xml = self.xml.replace(b'</sheetData>', ''.join(lines).encode('utf-8') + b'</sheetData>')
            last = f'{chr(64+len(rows[0]))}{len(self.rows)+len(rows)}'
            xml = re.sub(rb'<dimension\s+ref="[^"]+"\s*/>', f'<dimension ref="A1:{last}"/>'.encode(), xml, count=1)
            out = io.BytesIO()
            with ZipFile(io.BytesIO(self.raw)) as old, ZipFile(out, 'w') as new:
                for item in old.infolist():
                    new.writestr(item, xml if item.filename == self.part else old.read(item))
            raw = out.getvalue()
        if Register(self.path, raw).rows != self.rows + rows:
            raise Trouble('the new rows did not come out right, so I left the sheet alone')
        return raw


def replace(path, raw, check):
    """Keep the original's Windows permissions and alternate streams. Check again just before the swap."""
    try:
        with tempfile.TemporaryDirectory(dir=path.parent) as work:
            part = os.path.join(work, 'register.tmp')
            with open(part, 'xb') as f:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())

            def swap():
                check()
                if not ctypes.WinDLL('kernel32', use_last_error=True).ReplaceFileW(str(path), part, None, 0, None, None):
                    code = ctypes.get_last_error()
                    if code == 1175:                    # the old one could not be taken away, and both are as they were
                        raise PermissionError(code, 'the file is held')
                    raise ctypes.WinError(code)
            pc.patient(swap)                            # a virus scanner reads what was written just now
    except OSError as e:
        raise Trouble('Windows could not replace the register. Close it in other programs and check the file') from e


def save(host, register, raw, check):
    from pdfform import digest
    path, old = register.path, register.raw
    replace(path, raw, check)
    mark, expected = tidy.file_mark(path), digest(raw)

    def unchanged():
        if not mark or tidy.file_mark(path) != mark or digest(path.read_bytes()) != expected:
            raise undo.Left('The sheet changed since, so I left it alone.')

    def back():
        unchanged()
        if not host.approve('Remove the appended invoice rows', str(path)):
            raise PermissionError('invoice rows')
        replace(path, old, unchanged)
        if path.read_bytes() != old:
            raise undo.Left('I could not verify the original sheet.')

    undo.note(host, 'files', 'the invoice rows', back, batch=True)
    if not mark or path.read_bytes() != raw:
        raise Trouble('the register was replaced but I could not verify it. Check before trying again')
