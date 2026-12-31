"""The part of undo.Past that survives closing the bar. Data only, never saved Python or commands."""
import base64
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import sqlite3
import time

BOOK = 'undo.db'
DAY = 86400
LIMIT = 32 << 20


def protect(data, opening=False):
    # This is the Windows app. Linux lab runs use disposable, isolated profiles.
    if os.name == 'nt':
        import agenda
        return agenda.locked(data, opening)
    return data


def encode(value):
    if isinstance(value, bytes):
        return {'$bytes': base64.b64encode(value).decode('ascii')}
    if isinstance(value, Path):
        return str(value)
    raise TypeError('unsupported undo receipt')


def decode(obj):
    return base64.b64decode(obj['$bytes'], validate=True) if list(obj) == ['$bytes'] else obj


class Store:
    def __init__(self, data):
        self.path = Path(data) / BOOK

    @contextmanager
    def open(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.path, timeout=1)) as db, db:
                db.execute('pragma secure_delete=ON')
                db.execute('begin immediate')
                db.execute('create table if not exists deeds(n integer primary key, at real, job real, body blob)')
                yield db
        except sqlite3.Error as e:
            raise OSError('Could not update the local undo history') from e

    def load(self):
        if not self.path.exists():
            return []
        with self.open() as db:
            db.execute('delete from deeds where at<=?', (time.time() - DAY,))
            return [json.loads(protect(row[0], True), object_hook=decode) for row in db.execute('select body from deeds order by n')]

    def save(self, d, who):
        record = dict(n=d.n, job=d.job, at=d.at, kind=d.kind, said=d.said[:500], who=who,
                      place=getattr(d, 'place', ''), group=getattr(d, 'group', ''), batch=getattr(d, 'batch', False),
                      link=getattr(d, 'link', ''), receipt=getattr(d, 'receipt', None))
        import sent
        # A private step still prevents accidentally undoing an older job.
        if sent.BOOK.here():
            record.update(receipt=None, said='I left a private step alone.', group='', place='', link='', who='')
        elif not record['receipt'] and (d.back or d.settle):
            record['said'] = f"I can't restore {record['place'] or d.kind} after closing TerpPilot."
        if record['receipt'] and len(record['receipt'].get('old') or b'') > LIMIT // 2:
            record.update(receipt=None, said=f"{record['place']} was too large to keep for undo.")
        raw = json.dumps(record, default=encode, separators=(',', ':')).encode()
        if len(raw) > LIMIT - 4096:
            record.update(receipt=None, said='That step was too large to keep for undo.')
            raw = json.dumps(record).encode()
        with self.open() as db:
            db.execute('insert or replace into deeds values(?,?,?,?)', (d.n, d.at, d.job, protect(raw)))
            db.execute('delete from deeds where at<=?', (time.time() - DAY,))
            # Never leave just a tail of a large job looking like the whole job.
            total = count = 0
            jobs = db.execute('select job,sum(length(body)),count(*) from deeds group by job order by max(n) desc').fetchall()
            for job, size, number in jobs:
                total += size
                count += number
                if total > LIMIT or count > 500:
                    db.execute('delete from deeds where job=?', (job,))
                    if job == d.job:
                        record.update(receipt=None, said='The whole job did not fit in undo history. Earlier steps remain.')
                        db.execute('insert into deeds values(?,?,?,?)', (d.n, d.at, d.job, protect(json.dumps(record).encode())))

    def remove(self, n):
        with self.open() as db:
            db.execute('delete from deeds where n=?', (n,))

    def clear_before(self, before):
        with self.open() as db:
            db.execute('delete from deeds where at<=?', (before,))

    def clear(self, since):
        if not self.path.exists():
            return
        with self.open() as db:
            db.execute('delete from deeds where at>=?', (since,))
        if not since:
            self.path.unlink(missing_ok=True)       # "delete everything you have on me": not even an empty book stays
