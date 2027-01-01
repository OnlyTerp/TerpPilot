"""F100. Real Windows sharing denials on disposable calendars with synthetic keys."""
import base64
import ctypes
import json
import sqlite3
import sys
import tempfile
import unittest
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import agenda
import ics
import mailstore
import pc


@contextmanager
def exclusive(path):
    dll = ctypes.WinDLL("kernel32", use_last_error=True)
    create = dll.CreateFileW
    create.argtypes = (ctypes.c_wchar_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p,
                       ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p)
    create.restype = ctypes.c_void_p
    def alone():
        got = create(str(path), 0x80000000, 0, None, 3, 0, None)
        if got == ctypes.c_void_p(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        return got
    handle = pc.patient(alone)          # a virus scanner can still have a file open that was written just now

    def release():
        nonlocal handle
        if handle is not None:
            if not dll.CloseHandle(ctypes.c_void_p(handle)):
                raise ctypes.WinError(ctypes.get_last_error())
            handle = None

    try:
        yield release
    finally:
        release()


class CalendarStore(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.host = SimpleNamespace(data=Path(folder), addons={}, push=lambda **k: None, timers=SimpleNamespace(list=[]),
                                    s=SimpleNamespace(refresh=lambda: None), terppilot=SimpleNamespace(check=lambda: None))
        self.path = self.host.data / "calendar.json"
        self.rows = [dict(host=name + ".invalid", key=base64.b64encode((name * 8).encode()).decode()) for name in ("alpha", "beta")]
        self.original = json.dumps(dict(hinted=True, calendars=self.rows)).encode()
        self.path.write_bytes(self.original)
        self.enterContext(patch.object(agenda, "locked", lambda data, back=False: data))
        self.enterContext(patch.object(agenda.Feed, "read", return_value=None))

    def opened(self, rows):
        a = agenda.Agenda(self.host)
        self.assertFalse(a.unread)
        self.assertTrue(a.hinted)
        self.assertEqual([(f.home, f.key) for f in a.feeds], [(row["host"], row["key"]) for row in rows])
        return a

    def edit(self, a):
        self.assertFalse(a.asked(dict(do="drop", id=self.rows[1]["key"][-16:])))
        self.opened(self.rows[:1])

    def denied(self, until):
        failures = []
        read = Path.read_bytes
        with exclusive(self.path) as unlock:
            def counted(path):
                try:
                    return read(path)
                except PermissionError:
                    if path == self.path:
                        failures.append(1)
                        if len(failures) == until:
                            unlock()
                    raise
            with patch.object(Path, "read_bytes", counted):
                a = agenda.Agenda(self.host)
        self.assertEqual(len(failures), until)
        self.assertEqual(self.path.read_bytes(), self.original)
        return a

    def test_last_retry_then_edit_restart(self):
        a = self.denied(29)
        self.assertTrue(a.hinted)
        self.assertFalse(a.unread)
        self.assertEqual([f.home for f in a.feeds], [r["host"] for r in self.rows])
        self.edit(a)

    def test_persistent_lock_then_unlock_restart(self):
        a = self.denied(30)
        self.assertTrue(a.unread)
        a.brief(datetime(2026, 8, 1))
        with self.assertRaises(pc.Trouble):
            a.change([agenda.Feed("new", "new.invalid", "bmV3")])
        self.assertFalse(a.feeds)
        self.assertEqual(self.path.read_bytes(), self.original)
        self.edit(self.opened(self.rows))

    def test_write_denied_then_recovered(self):
        a = self.opened(self.rows)
        with exclusive(self.path), self.assertRaises(pc.Busy):
            a.change(a.feeds[:1])
        self.assertEqual(len(a.feeds), 2)
        self.assertEqual(self.path.read_bytes(), self.original)
        self.assertFalse(self.path.with_name("calendar.json.new").exists())
        self.edit(a)

    def test_first_launch_can_save(self):
        self.path.unlink()
        a = agenda.Agenda(self.host)
        self.assertFalse(a.unread)
        a.brief(datetime(2026, 8, 1))
        self.opened([])

    def test_interrupted_startup_read_then_restored(self):
        for raw in (b"", self.original[:-5], json.dumps(dict(calendars=[self.rows[0], {}])).encode()):
            with self.subTest(length=len(raw)):
                self.path.write_bytes(raw)
                a = agenda.Agenda(self.host)
                self.path.write_bytes(self.original)
                a.brief(datetime(2026, 8, 1))
                self.assertEqual(self.path.read_bytes(), self.original)
                with self.assertRaises(pc.Trouble):
                    a.change([])
                self.assertEqual(self.path.read_bytes(), self.original)
                self.edit(self.opened(self.rows))

    def test_missing_during_startup_then_restored(self):
        self.path.unlink()
        a = agenda.Agenda(self.host)
        self.path.write_bytes(self.original)
        a.brief(datetime(2026, 8, 1))
        self.assertEqual(self.path.read_bytes(), self.original)
        self.edit(self.opened(self.rows))

    def test_external_edit_while_saving(self):
        a = self.opened(self.rows)
        other = json.dumps(dict(hinted=True, calendars=self.rows[::-1])).encode()
        def changed(commit):
            self.path.write_bytes(other)
            return commit()
        with patch.object(pc, "patient", changed), self.assertRaises(pc.Trouble):
            a.change(a.feeds[:1])
        self.assertEqual(self.path.read_bytes(), other)
        self.assertFalse(self.path.with_name("calendar.json.new").exists())
        self.assertEqual(len(a.feeds), 2)
        self.opened(self.rows[::-1])

    def test_forget_keeps_failed_delete_safe_and_successful_delete_writable(self):
        a = self.opened(self.rows)
        a.forget()
        with self.assertRaises(pc.Trouble):
            a.save()
        self.assertEqual(self.path.read_bytes(), self.original)
        self.path.unlink()
        a.save()
        self.assertFalse(agenda.Agenda(self.host).feeds)

    def test_successive_edits_and_unopenable_key(self):
        with patch.object(agenda, "locked", side_effect=OSError):
            a = self.opened(self.rows)
            self.assertTrue(a.feeds[0].wrong)
            self.edit(a)
            a.change([])
            self.opened([])


class ThunderbirdSeries(unittest.TestCase):
    """A series in Thunderbird's own calendar, as it stands in calendar-data/local.sqlite."""

    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript("""create table cal_events (cal_id text, id text, title text, flags integer, event_start integer, event_end integer, event_start_tz text, event_end_tz text, recurrence_id integer, recurrence_id_tz text, ical_status text);
            create table cal_properties (item_id text, key text, value blob, recurrence_id integer, recurrence_id_tz text); create table cal_recurrence (item_id text, icalString text);
            create table cal_attendees (item_id text, icalString text, recurrence_id integer, recurrence_id_tz text);""")

    def add(self, title, start, zone, rule="", day=None, flags=0):
        """start and day: on the clock of that zone."""
        us = lambda wall: int((wall.replace(tzinfo=timezone.utc) if zone == "floating" else datetime.fromtimestamp(ics.zone(zone).stamp(wall), timezone.utc)).timestamp()) * 10 ** 6
        long = timedelta(days=1) if flags & 8 else timedelta(minutes=30)
        self.db.execute("insert into cal_events values ('c', 'x', ?, ?, ?, ?, ?, ?, ?, ?, null)", (title, flags, us(start), us(start + long), zone, zone, day and us(day), day and zone))
        if rule:
            self.db.execute("insert into cal_recurrence values ('x', ?)", (rule,))
        return day and us(day)

    def told(self, since, until, zone):
        place = ics.zone(zone)
        cal = ics.Calendar(mailstore.Thunderbird.text(self.db).encode(), here=place)
        self.assertFalse(cal.odd)
        return [(e.name, e.where, place.wall(e.start)) for e in sorted(cal.between(place.stamp(since), place.stamp(until)), key=lambda e: e.start)]

    def test_same_hour_after_the_clocks_change(self):
        self.add("Team", datetime(2026, 10, 16, 9), "Europe/Berlin", "RRULE:FREQ=WEEKLY")
        self.assertEqual([x[2] for x in self.told(datetime(2026, 10, 15), datetime(2026, 11, 1), "Europe/Berlin")], [datetime(2026, 10, 16, 9), datetime(2026, 10, 23, 9), datetime(2026, 10, 30, 9)])

    def test_same_weekday_where_utc_has_another_one(self):
        for zone, hour in (("America/New_York", 20), ("Australia/Sydney", 9)):
            with self.subTest(zone=zone):
                self.db.execute("delete from cal_events")
                self.db.execute("delete from cal_recurrence")
                self.add("Choir", datetime(2026, 7, 6, hour), zone, "RRULE:FREQ=WEEKLY;BYDAY=MO")
                self.assertEqual([x[2] for x in self.told(datetime(2026, 7, 5), datetime(2026, 7, 21), zone)], [datetime(2026, 7, d, hour) for d in (6, 13, 20)])

    def test_one_day_moved(self):
        self.add("Team", datetime(2026, 7, 3, 9), "Europe/Berlin", "RRULE:FREQ=WEEKLY;COUNT=3")
        day = self.add("Team, later", datetime(2026, 7, 11, 14), "Europe/Berlin", day=datetime(2026, 7, 10, 9))
        self.db.executemany("insert into cal_properties values ('x', 'LOCATION', ?, ?, null)", [("Room 1", None), ("Room 2", day)])
        self.assertEqual(self.told(datetime(2026, 7, 1), datetime(2026, 7, 31), "Europe/Berlin"),
                         [("Team", "Room 1", datetime(2026, 7, 3, 9)), ("Team, later", "Room 2", datetime(2026, 7, 11, 14)), ("Team", "Room 1", datetime(2026, 7, 17, 9))])

    def test_a_whole_day_moved(self):
        self.add("Bins", datetime(2026, 7, 6), "floating", "RRULE:FREQ=WEEKLY;COUNT=2", flags=8)
        self.add("Bins", datetime(2026, 7, 14), "floating", day=datetime(2026, 7, 13), flags=8)
        self.assertEqual([x[2].date() for x in self.told(datetime(2026, 7, 1), datetime(2026, 7, 31), "Europe/Berlin")], [date(2026, 7, 6), date(2026, 7, 14)])


if __name__ == "__main__":
    unittest.main(verbosity=2)
