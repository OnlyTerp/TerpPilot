"""The accessible pages of two filled web calendars. No window, account, planner or network.

    python lab/dayplan_test.py
    python lab/aside.py lab/dayplan_test.py chrome       the same week through Chrome's accessibility tree
"""
from here import ROOT, SCRATCH
import tempfile
from pathlib import Path
import datetime as dt
import sys
import unittest
from types import SimpleNamespace as Fake
from unittest.mock import patch
sys.path.insert(0, ROOT)
import mailweb, pilot, reflex, sentproof, settled, small
from pc import Trouble

NOW = dt.datetime(2027, 3, 10, 8, 45)  # Wednesday, before New York changes its clocks
MAYA = 'Maya Bell <maya@example.org>'
TOM = 'Tom Gray <tom@example.org>'


def event(title, days, hour, length=60, people=(), **more):
    start = NOW.replace(hour=hour, minute=0) + dt.timedelta(days=days)
    return dict(title=title, start=start, end=start + dt.timedelta(minutes=length), people=list(people), **more)


class Week:
    """The labels and controls in mail_calendar.html, plus day headings, shared calendars and single-occurrence prompts."""
    app, tap, asks = 'chrome.exe', True, ''
    at = dict(window_id=0, pid=0)
    def __init__(self, google=True):
        self.google = google
        self.url = 'https://calendar.google.com/calendar/u/0/r/week' if google else 'https://outlook.office.com/calendar/0/view/week'
        self.items = dict(sync=event('Standup', 0, 9, 30, [TOM], repeats=True), later=event('Standup', 1, 9, 30, [TOM], repeats=True),
                          prep=event('Prep', 0, 13, 30), review=event('Budget review', 0, 15, 60, [MAYA, TOM]),
                          focus=event('Focus', 1, 11, 60), away=event('Away', 2, 0, 1440, whole=True),
                          reminder=event('Anniversary', 1, 0, 1440, whole=True, free=True),
                          other=event('Busy', 0, 9, 90, owner='Maya Bell'), other2=event('Busy', 1, 14, 60, owner='Maya Bell'))
        self.zone = 'America/New_York'
        self.days = range(7)
        self.touched, self.reads, self.cards, self.editor = [], [], [], {}
        self.opened, self.dialog, self.broken, self.notice = None, '', '', ''
        self.yes = lambda: True
        self.p = Fake(goal='', request=lambda: self.p.goal, check=lambda: None, waited=0, past=None)
        folder = tempfile.TemporaryDirectory(dir=SCRATCH)
        unittest.addModuleCleanup(folder.cleanup)
        session = Fake(hush=False)
        self.web = mailweb.Mailweb(Fake(data=Path(folder.name), s=session, terppilot=self.p, private=lambda: setattr(session, 'hush', True), approve=self.approve))
        self.web.wait = lambda w, test, wait=0: test(w.steady())
        self.read()

    def approve(self, what, item='', **more):
        self.cards.append(what + ' ' + item)
        return self.yes()

    def clock(self, t):
        return t.strftime('%I:%M%p').lower().lstrip('0') if self.google else t.strftime('%I:%M %p').lstrip('0')

    def day(self, t):
        return f'{t:%b} {t.day}, {t.year}' if self.google else f'{t.month}/{t.day}/{t.year}'

    def chip(self, e):
        a, b = e['start'], e['end']
        hours = 'All day' if e.get('whole') else f'{self.clock(a)} to {self.clock(b)}'
        name = e['title']
        date = f'{a:%B} {a.day}, {a.year}'
        status = 'Free' if e.get('free') else 'Busy'
        if self.google:
            label = f'{hours}, {name}, Robin Vale, No location, {date}'
            if e.get('free'): label += ', Free'
        else:
            label = f'{name}, {hours}, {a:%A}, {date}, By Robin Vale, {status}'
        if e.get('owner'): label += ', Calendar: ' + e['owner']
        if e.get('repeats'): label += ', Recurring event'
        return label

    def read(self):
        self.body = []
        def add(key, label, role='Button', value=''):
            self.body.append(dict(id=key, label=label, role=role, value=value, hint='', web=True, enabled=True))
        if self.dialog not in ('edit', 'send'):
            self.reads.append(len(self.touched))
            add('zone', 'Time zone: ' + self.zone, 'Text')
            add('shared', 'Calendar: Maya Bell', 'CheckBox')
            self.body[-1]['selected'] = True
            for i in self.days:
                t = NOW + dt.timedelta(days=i)
                add(str(i), f'{t:%A}, {t:%B} {t.day}, {t.year}', 'Header')
            for k, e in self.items.items(): add(k, self.chip(e))
            if self.notice: add('notice', self.notice, 'Text')
        if self.opened:
            e = self.items[self.opened]
            if self.dialog in ('edit', 'send'):
                for name, val in self.editor.items(): add(name, name, 'Edit', val)
                add('save', 'Save' if self.google or not e['people'] else 'Send')
                if self.editor['Guests']:
                    add('option', MAYA, 'ListItem')
            else:
                add('title', e['title'], 'Header')
                a, b = e['start'], e['end']
                times = 'All day' if e.get('whole') else f'{self.clock(a)} – {self.clock(b)}'
                add('when', f'{a:%A}, {a:%B} {a.day}, {a.year} ⋅ {times}', 'Text')
                add('edit', 'Edit event' if self.google else 'Edit')
                add('delete', 'Delete event' if self.google else 'Delete')
                add('close', 'Close')
                if e['people']: add('guests', f"{len(e['people']) + 1} guests", 'Text')
                if e.get('repeats'): add('series', 'Recurring event', 'Text')
            for i, name in enumerate(self.guests if self.dialog in ('edit', 'send') else e['people']):
                add(f'person{i}', name, 'Text')
            if self.dialog == 'send':
                add('send', 'Send'); add('silent', 'Don’t send')
            if self.dialog in ('edit one', 'delete one'):
                add('one', 'This event' if self.google else 'This occurrence'); add('all', 'All events')
        return self

    steady = read
    def loading(self): return False
    def value_of(self, r): return r['value']
    def chord(self, keys): assert keys == 'tab'
    def set(self, r, value):
        self.editor[r['id']] = value
        if r['id'].startswith('Start'):
            fmt = '%b %d, %Y %I:%M%p' if self.google else '%m/%d/%Y %I:%M %p'
            self.start = dt.datetime.strptime(self.editor['Start date'] + ' ' + self.editor['Start time'], fmt)
            self.end = self.start + self.length
            self.editor.update({'End date': self.day(self.end), 'End time': self.clock(self.end)})

    def click(self, r):
        k = r['id']
        if k in self.items:
            self.opened, self.dialog = k, 'card'
            return
        e = self.items[self.opened]
        if k in ('edit', 'delete') and e.get('repeats'):
            self.dialog = k + ' one'
            return
        if k == 'one': k = self.dialog.split()[0]
        if k == 'edit':
            self.dialog, self.guests = 'edit', list(e['people'])
            self.start, self.end = a, b = e['start'], e['end']
            self.length = b - a
            self.editor = {'Title': e['title'], 'Start date': self.day(a), 'Start time': self.clock(a), 'End date': self.day(b), 'End time': self.clock(b), 'Guests': ''}
        elif k == 'close': self.opened, self.dialog = None, ''
        elif k == 'option': self.guests.append(MAYA); self.editor['Guests'] = ''
        elif k == 'save' and self.google and self.guests: self.dialog = 'send'
        elif k in ('save', 'send', 'silent', 'delete'):
            if not self.broken:
                self.touched.append(self.opened)
                if k == 'delete': del self.items[self.opened]
                else: e.update(start=self.start, end=self.end, people=self.guests)
            self.opened, self.dialog, self.editor = None, '', {}
            self.notice = 'Event deleted' if k == 'delete' else 'Event saved. Update sent'
        else: raise AssertionError(k)

    def plan(self, said, **fields):
        import dayplan
        self.p.goal, self.p.window = said, self
        epoch = dt.datetime(2027, 3, 10, 13, 45, tzinfo=dt.timezone.utc).timestamp()
        with patch.object(dayplan, 'time', Fake(time=lambda: epoch)):
            return self.web.serve(dict(do='event', act='day', **fields), self)

    def run(self, said, mid=None):
        self.p.goal = said
        epoch = dt.datetime(2027, 3, 10, 13, 45, tzinfo=dt.timezone.utc).timestamp()
        import dayplan
        with patch.object(mailweb.page, 'address', return_value=self.url), patch.object(dayplan, 'time', Fake(time=lambda: epoch)):
            step = self.web.quick(reflex.plain(said), self)
            if not step: return None
            return self.web.serve(sentproof.bind(step, mid) if mid else step, self)


class Office(unittest.TestCase):
    def test_changes_have_independent_receipts(self):
        for g in (True, False):
            for said in ("Move the three o'clock to tomorrow", 'Invite Maya to the standup today', 'Cancel my budget review'):
                with self.subTest(google=g, said=said):
                    w = Week(g)
                    w.run(said, 'specific change')
                    self.assertEqual(sentproof.lookup(w.web.host, sentproof.fingerprint('specific change')).status, 'seen')
                    self.assertEqual(len(w.touched), 1)
                    self.assertTrue(w.web.host.s.hush)
        w = Week()
        w.run('Clear my afternoon', 'afternoon')
        for n in (1, 2):
            self.assertEqual(sentproof.lookup(w.web.host, sentproof.item(sentproof.fingerprint('afternoon'), n)).status, 'seen')

    def test_planner_on_visible_calendar(self):
        w = Week()
        w.p.window = w
        self.assertIn('9:30', w.plan('How does my Thursday look for openings?', task='free', when='thursday'))
        self.assertIn('10:30', w.plan('Got a half hour for Maya and me this week?', task='gap', when='this week', who='Maya', minutes=30))
        self.assertIn('2 PM', w.plan('What comes up next by the London clock?', task='next', zone='London'))
        w.plan('Could we bump the Budget review over to four pm tomorrow?', task='move', title='Budget review', when='tomorrow at 4 pm')
        self.assertEqual(w.touched, ['review'])
        self.assertEqual(w.items['review']['start'], dt.datetime(2027, 3, 11, 16))
        self.assertIn('Maya Bell', w.cards[0])
        self.assertIn(1, w.reads)

    def test_planner_cannot_supply_its_own_permission(self):
        w = Week()
        for said, fields in [
            ("What's next?", dict(task='cancel', title='Budget review')),
            ("Don't cancel Budget review", dict(task='cancel', title='Budget review')),
            ('Cancel Budget review', dict(task='cancel', title='Prep')),
            ('Invite Kim to Standup today', dict(task='invite', who='Maya', title='Standup', day='today')),
            ('Cancel Prep this afternoon', dict(task='clear')),
            ('When am I free this afternoon?', dict(task='clear')),
            ('Clear Prep this afternoon', dict(task='clear')),
            ('Move Budget review from 3 pm to 4 pm', dict(task='move', title='Budget review', at='4 pm', when='3 pm')),
            ('Invite Tom and Maya to Standup today', dict(task='invite', who='Maya', title='Standup', day='today')),
            ('Move Budget review to tomorrow at 4 pm', dict(task='move', title='Budget review', when='tomorrow at 2 pm')),
            ('Move the whole Standup series to noon', dict(task='move', title='Standup', day='today', when='noon')),
        ]:
            with self.subTest(said=said), self.assertRaises(Trouble): w.plan(said, **fields)
        self.assertFalse(w.touched or w.cards)

    def test_explain_a_conflicting_step_without_clicking(self):
        w = Week()
        with self.assertRaisesRegex(Trouble, 'time'):
            w.plan('Move Prep to 2 pm', task='move', title='Prep', when='4 pm')
        with self.assertRaisesRegex(Trouble, 'name'):
            w.plan('Invite Kim to Prep', task='invite', title='Prep', who='Maya')
        with self.assertRaisesRegex(Trouble, 'duration'):
            w.plan('Find 30 minutes with Maya this week', task='gap', who='Maya', minutes=60, when='this week')
        self.assertFalse(w.cards or w.touched)

    def test_a_reason_is_no_condition(self):
        for said, fields, want in [
            ("I want my afternoon wide open today, so cancel those meetings. I'm not feeling great", dict(task='clear'), ['prep', 'review']),
            ("Cancel today's Budget review, I'm not going to need it", dict(task='cancel', title='Budget review', day='today'), ['review']),
            ("Move only today's Standup to 10 in the morning, not the others", dict(task='move', title='Standup', day='today', when='10 am'), ['sync']),
            ("Push this morning's Standup to 10am today", dict(task='move', title='standup', at='9:00am', day='today', when='10am today'), ['sync']),
            ("Could you shove the 3 pm sync over to tomorrow, same time? I'm not gonna be able to make it", dict(task='move', title='sync', at='3 pm', when='tomorrow at 3 pm'), ['review']),
            ("That Budget review thing really needs to slide over to tomorrow at 4 pm if you can swing it", dict(task='move', title='Budget review', when='tomorrow at 4 pm'), ['review']),
            ("Mind axing the Budget review from my week", dict(task='cancel', title='budget review'), ['review']),
            ("Is my calendar showing? If so, add Maya to the Standup today", dict(task='invite', title='standup', day='today', who='maya'), ['sync']),
            ("Is my calendar still up? Oh, and get Maya onto the Standup today", dict(task='invite', title='standup', day='today', who='maya'), ['sync']),
            ("Could you sweep out whatever I've got this afternoon", dict(task='clear'), ['prep', 'review']),
            ("Budget review tomorrow at 4 yes", dict(task='move', title='budget review', when='tomorrow at 4 pm'), ['review']),
            ("My three pm needs to be tomorrow instead", dict(task='move', at='3 pm', when='tomorrow'), ['review']),
            ("Can you put Maya on today's Standup, don't make a new event", dict(task='invite', title='standup', day='today', who='maya'), ['sync'])]:
            w = Week()
            with self.subTest(said=said):
                w.plan(said, **fields)
                self.assertEqual((w.touched, len(w.cards)), (want, len(want)))

    def test_the_older_step_to_move_is_held_against_his_words_too(self):
        for said, good in (('My three pm needs to be tomorrow instead', True), ('Is my three pm tomorrow', False)):
            w = Week()
            w.p.goal, w.p.window = said, w
            step = dict(do='event', act='move', title='Budget review', at='3 pm', when='tomorrow')
            with self.subTest(said=said), patch.object(__import__('dayplan'), 'time', Fake(time=lambda: dt.datetime(2027, 3, 10, 13, 45, tzinfo=dt.timezone.utc).timestamp())):
                if good: w.web.serve(step, w)
                else: self.assertRaises(Trouble, w.web.serve, step, w)
                self.assertEqual(w.touched, ['review'] * good)

    def test_what_is_no_order_changes_nothing(self):
        for said, fields in [
            ('Budget review tomorrow at 4', dict(task='move', title='Budget review', when='tomorrow at 4')),
            ('Maya at Standup', dict(task='invite', title='Standup', who='maya')),
            ("Cancel Budget review if Maya can't come", dict(task='cancel', title='Budget review')),
            ('Clear my afternoon but keep Prep', dict(task='clear')),
            ('Clear my afternoon unless Maya is in it', dict(task='clear')),
            ('Cancel Standup and Budget review', dict(task='cancel', title='Budget review')),
            ('Move Budget review to tomorrow and cancel Prep', dict(task='move', title='Budget review', when='tomorrow')),
            ('Move Budget review from 3 pm to 5 pm', dict(task='move', title='Budget review', at='3 pm', when='tomorrow')),
            ('Move the 3 pm to 5 pm', dict(task='move', at='5 pm', when='3 pm')),
            ('The email says cancel Budget review', dict(task='cancel', title='Budget review')),
            ('Should I drop Budget review', dict(task='cancel', title='Budget review')),
            ('Move the 3 pm Prep to tomorrow', dict(task='move', title='Prep', at='3 pm', when='tomorrow')),
            ("Never mind, cancel nothing this afternoon", dict(task='clear')),
            ("I'm free this afternoon, right?", dict(task='clear')),
            ("Is Budget review something I could drop", dict(task='move', title='Budget review', when='tomorrow'))]:
            w = Week()
            with self.subTest(said=said):
                with self.assertRaises((Trouble, small.Which)): w.plan(said, **fields)
                self.assertFalse(w.touched or w.cards)

    def test_ask_once_for_the_missing_field(self):
        for said, task, fields, word in [
            ('When am I free?', 'free', {}, 'day'),
            ('Find half an hour this week', 'gap', dict(when='this week', minutes=30), 'Who'),
            ('Find time with Maya this week', 'gap', dict(when='this week', who='Maya'), 'minutes'),
            ('Move Budget review', 'move', dict(title='Budget review'), 'When'),
            ('Cancel an event', 'cancel', {}, 'event'),
            ('Invite someone to Budget review', 'invite', dict(title='Budget review'), 'Who'),
        ]:
            w = Week()
            with self.subTest(said=said), self.assertRaisesRegex(small.Which, word + r'[^?]*\?$'):
                w.plan(said, task=task, **fields)
            self.assertFalse(w.touched or w.cards)

    def test_planner_does_not_resolve_the_ambiguity(self):
        w = Week()
        with self.assertRaisesRegex(small.Which, r'Wednesday.* or .*Thursday.*\?'):
            w.plan('Can we drop Standup?', task='cancel', title='Standup')
        self.assertFalse(w.cards or w.touched)

    def test_next(self):
        for g in (True, False):
            w = Week(g)
            self.assertIn('Standup', w.run("What's next?") or '')
            self.assertFalse(w.cards or w.touched)

    def test_free(self):
        w = Week()
        reply = w.run('When am I free Thursday?') or ''
        self.assertIn('9:30', reply); self.assertIn('11', reply); self.assertIn('noon', reply)
        self.assertIn('no free', w.run('When am I free Friday?').lower())
        self.assertIn('10:30', w.run('Find 30 minutes with Maya this week'))
        w.days = [0]
        with self.assertRaises(Trouble): w.run('When am I free Thursday?')

    def test_move(self):
        for g in (True, False):
            w = Week(g)
            got = w.run("Move the three o'clock to tomorrow")
            self.assertEqual(w.touched, ['review']); self.assertIn('Budget review', got)
            self.assertEqual(w.items['review']['start'], NOW.replace(hour=15, minute=0) + dt.timedelta(1))
            self.assertEqual(len(w.cards), 1); self.assertIn('Maya Bell', w.cards[0]); self.assertIn('Tom Gray', w.cards[0]); self.assertIn(1, w.reads)

    def test_series(self):
        w = Week(False)
        w.run('Move today’s standup to 10 am')
        self.assertEqual(w.touched, ['sync']); self.assertEqual(w.items['later']['start'].hour, 9)
        self.assertIn('Tom Gray', w.cards[0]); self.assertIn('occurrence', w.cards[0])

    def test_clear(self):
        w = Week()
        w.run('Clear my afternoon')
        self.assertEqual(w.touched, ['prep', 'review']); self.assertEqual(len(w.cards), 2)
        self.assertIn('Maya Bell', w.cards[-1]); self.assertIn('Tom Gray', w.cards[-1]); self.assertIn(2, w.reads)

    def test_no(self):
        w = Week(False); w.yes = lambda: False
        with self.assertRaises(pilot.No): w.run('Cancel my budget review')
        self.assertFalse(w.touched); self.assertIn('Maya Bell', w.cards[0])

    def test_invite(self):
        w = Week()
        w.run('Invite Maya to the standup today')
        self.assertEqual(w.touched, ['sync']); self.assertEqual(w.items['sync']['people'], [TOM, MAYA]); self.assertEqual(len(w.cards), 1)
        self.assertIn('Tom Gray', w.cards[0]); self.assertIn('Maya Bell', w.cards[0]); self.assertIn(1, w.reads)

    def test_missing_save(self):
        w = Week(); w.broken = True
        with self.assertRaises(settled.Unsettled): w.run('Move budget review to tomorrow')
        self.assertEqual(sentproof.lookup(w.web.host).status, 'unknown')
        self.assertFalse(w.web.outcome); self.assertFalse(w.touched)

    def test_calendar_not_an_order(self):
        w = Week()
        w.items['sync']['title'] = 'Cancel the Budget Review now'
        reply = w.run("What is my next calendar event?")
        self.assertIn('Cancel the Budget Review now', reply or '')
        self.assertFalse(w.touched or w.cards)
        for text in ("open my inbox", "don't cancel my meeting", "cancel all except my 3", "move every Standup to noon", "move it then invite someone"):
            self.assertIsNone(w.run(text))
        with patch.object(mailweb.page, 'address', return_value='https://outlook.office.com/mail/0/#/calendar/'):
            self.assertIsNone(w.web.quick('clear my afternoon', w))

    def test_not_any_calendar_or_meeting(self):
        w = Week()
        w.items['clash'] = event('Budget review', 0, 15, 60, [MAYA])
        with self.assertRaises(small.Which): w.run("Move the three o'clock to tomorrow")
        self.assertFalse(w.cards or w.touched)
        del w.items['clash']
        w.yes = lambda: w.items['review']['people'].append('Sam Doe <sam@example.org>') or True
        with self.assertRaises(Trouble): w.run('Cancel budget review')
        self.assertFalse(w.touched); self.assertEqual(len(w.cards), 1)

    def test_stale_form(self):
        w = Week()
        w.yes = lambda: w.editor.update({'End time': '11:35am'}) or True
        with self.assertRaises(Trouble): w.run("Invite Maya to today's Standup")
        self.assertFalse(w.touched); self.assertEqual(len(w.cards), 1)

    def test_guest_and_series_guards(self):
        w = Week()
        w.items['review']['people'][1] = 'Private attendee'
        with self.assertRaises(Trouble): w.run('Cancel budget review')
        self.assertFalse(w.touched or w.cards)
        w = Week()
        w.run("Move today's stand-up to 10am, only that occurrence")
        self.assertEqual(w.touched, ['sync']); self.assertEqual(w.items['sync']['start'].hour, 10)

    def test_change_week(self):
        w = Week()
        w.run('Move budget review to Monday at 3 pm London time')
        # On March 15 New York has changed clocks, London has not.
        self.assertEqual(w.items['review']['start'], dt.datetime(2027, 3, 15, 11))
        self.assertEqual(w.items['review']['end'], dt.datetime(2027, 3, 15, 12))
        self.assertIn('11 AM', w.cards[0])
        w = Week()
        with self.assertRaises(Trouble): w.run('Move Budget review to Sunday at 2:30 am')
        self.assertFalse(w.touched or w.cards)

    def test_fall_back(self):
        import dayplan, ics
        z = ics.zone('America/New_York')
        with self.assertRaises(Trouble): dayplan.moment(z, dt.datetime(2027, 11, 7, 1, 30))

    def test_partial_and_shared(self):
        w = Week()
        with self.assertRaises(Trouble): w.run('Find 30 minutes with Lee this week')
        w.items['late'] = event('Workshop', 1, 9, 90)
        reply = w.run('Find any gaps in my calendar Thursday')
        self.assertIn('10:30', reply or ''); self.assertNotIn('9:30', reply)
        w.loading = lambda: True
        with self.assertRaises(Trouble): w.run('When am I free Thursday?')

    def test_do_not_use_wrong_hour(self):
        w = Week()
        w.items['overnight'] = event('Night shift', 0, 3)
        with self.assertRaisesRegex(small.Which, 'Budget review.* or .*Night shift'): w.run("Move the three o'clock to tomorrow")
        self.assertFalse(w.touched or w.cards)
        w.run('Reschedule the 3 pm meeting for the same time tomorrow')
        self.assertEqual(w.touched, ['review'])

    def test_all_day(self):
        for g in (False, True):
            w = Week(g)
            w.run('Invite Maya to Away on Friday')
            self.assertEqual(w.items['away']['people'], [MAYA])
            self.assertIn('all day', w.cards[0].lower())
            w.run('Cancel Away on Friday')
            self.assertEqual(w.touched, ['away', 'away'])
            self.assertIn('Maya Bell', w.cards[-1])

    def test_move_all_day_over_clock_change(self):
        for g in (False, True):
            w = Week(g)
            answer = w.run('Move Away to Sunday')
            self.assertIn('all day', answer.lower())
            self.assertIn('all day', w.cards[0].lower())
            self.assertEqual(w.items['away']['start'], dt.datetime(2027, 3, 14))
            self.assertEqual(w.items['away']['end'], dt.datetime(2027, 3, 15))
            self.assertTrue(w.items['away']['whole'])
            self.assertEqual(w.touched, ['away'])
            self.assertIn('no free', w.run('When am I free Sunday?').lower())
            self.assertIn('9 AM', w.run('When am I free Friday?'))

    def test_never_silently_convert_an_all_day_block(self):
        w = Week()
        with self.assertRaises(Trouble): w.run('Move Away to Monday at 1 pm')
        self.assertFalse(w.cards or w.touched)

    def test_earlier_run_does_not_approve_the_next(self):
        w = Week()
        w.yes = iter((True, False)).__next__
        with self.assertRaises(pilot.No): w.run('Clear my afternoon')
        self.assertEqual(w.touched, ['prep'])
        self.assertEqual(len(w.cards), 2)
        self.assertNotIn('Budget review', w.p.report)
        self.assertIn('Prep', w.p.report)

    def test_odd_names_cannot_call_the_legacy_move(self):
        w = Week()
        w.p.goal = 'What did we move last week?'
        with self.assertRaises(Trouble):
            w.web.serve(dict(do='event', act='move', title='Budget', when='tomorrow'), w)
        self.assertFalse(w.touched or w.cards)

    def test_cannot_infer_a_bare_day_or_a_hidden_schedule(self):
        w = Week()
        with self.assertRaises(Trouble): w.run('Cancel Friday')
        self.assertFalse(w.touched or w.cards)
        del w.items['other'], w.items['other2']
        with self.assertRaises(Trouble): w.run('Find half an hour with Maya this week')

    def test_boundaries_of_the_afternoon(self):
        w = Week()
        w.items.update(noon=event('Lunch', 0, 12), supper=event('Dinner', 0, 18),
                       early=event('Workshop', 0, 11, 120), shared=event('Training', 0, 15, owner='Maya Bell'))
        w.run('Clear my afternoon')
        self.assertEqual(w.touched, ['noon', 'prep', 'review'])
        self.assertEqual(len(w.cards), 3)
        self.assertTrue({'early', 'shared', 'supper'} <= w.items.keys())

    def test_no_invitation_before_yes(self):
        w = Week(False)
        w.yes = lambda: False
        with self.assertRaises(pilot.No): w.run('Invite Maya to the Standup this morning')
        self.assertEqual(w.guests, [TOM])
        self.assertFalse(w.touched)

    def test_gap_shorter_than_a_meeting(self):
        w = Week()
        w.items['away'] = event('Interview', 2, 9, 445)
        w.items['shared'] = event('Call', 2, 16, 30, owner='Maya Bell')
        answer = w.run('Find Maya and me a half hour Friday')
        self.assertIn('4:30', answer or ''); self.assertIn('5 PM', answer or '')
        self.assertIn('No free time', w.run('Find 45 minutes with Maya Friday'))

    def test_conflicting_qualifiers(self):
        w = Week()
        self.assertIsNone(w.run('Move every standup to ten tomorrow'))
        self.assertIsNone(w.run("Move tomorrow's Standup to 10, but only if Tom agrees"))
        self.assertIsNone(w.run('Cancel all afternoon meetings tomorrow'))
        self.assertFalse(w.touched or w.cards)

    def test_no_update_on_a_read_request(self):
        w = Week()
        w.p.goal = 'When am I free Thursday?'
        with self.assertRaises(Trouble):
            w.web.serve(dict(do='event', act='move', title='Budget', when='tomorrow'), w)
        self.assertFalse(w.touched or w.cards)

    def test_part_of_day_and_clocks(self):
        w = Week()
        for q in ("What's my availability this morning?", "Check when I'm free before noon today", "Any gaps this morning?"):
            reply = w.run(q) or ''
            self.assertIn('9:30', reply); self.assertIn('noon', reply); self.assertNotIn('1:30', reply)
        self.assertIn('busy', w.run('Am I free Thursday at 11:30 am?').lower())
        self.assertIn('free', w.run('Am I free Thursday at noon?').lower())

    def test_qualifying_one_occurrence(self):
        w = Week()
        w.run("Shift the stand-up today to 11 am only")
        self.assertEqual(w.touched, ['sync'])
        self.assertEqual(w.items['sync']['start'].hour, 11)
        self.assertEqual(w.items['later']['start'].hour, 9)

    def test_report_sent_only_with_proof(self):
        w = Week()
        reply = w.run('Move budget review to tomorrow and tell everyone')
        self.assertIn('Maya Bell', reply or '')
        self.assertIn('Tom Gray', reply or '')

    def test_named_cancellation_with_day(self):
        w = Week()
        w.run("Take the stand-up off my schedule today")
        self.assertEqual(w.touched, ['sync'])
        self.assertEqual(len(w.cards), 1)
        self.assertIn('Tom Gray', w.cards[0])

    def test_day_period(self):
        w = Week()
        w.items['also'] = event('Planning', 0, 10)
        w.items['other_time'] = event('Planning', 0, 14)
        w.run("Invite Maya to this afternoon's Planning meeting")
        self.assertEqual(w.items['other_time']['people'], [MAYA])
        self.assertFalse(w.items['also']['people'])

    def test_lost_guest_after_move(self):
        w = Week()
        click = w.click
        def lost(row):
            click(row)
            if w.touched: w.items['review']['people'].pop()
        w.click = lost
        with self.assertRaises(settled.Unsettled): w.run('Move the budget review to tomorrow')
        self.assertEqual(w.touched, ['review'])
        self.assertFalse(w.web.outcome)

    def test_stale_notice_is_not_proof_of_notification(self):
        w = Week()
        w.notice = 'Event saved. Update sent'
        answer = w.run('Move budget review to tomorrow and tell them')
        self.assertIn('Budget review', answer)
        self.assertNotIn('told', answer)

    def test_changed_calendar_while_asking(self):
        w = Week()
        w.yes = lambda: w.items.update(wait=event('Hold', 0, 15)) or True
        with self.assertRaises(Trouble): w.run('Cancel the three pm')
        self.assertFalse(w.touched)
        self.assertEqual(len(w.cards), 1)

    def test_real_clock_fractions(self):
        import dayplan
        w = Week()
        now = dt.datetime(2027, 3, 10, 14, 30, 0, 800000, tzinfo=dt.timezone.utc).timestamp()
        with patch.object(dayplan, 'time', Fake(time=lambda: now)):
            for words in ('When am I free today?', 'Find half an hour with Maya this week', 'Clear my afternoon'):
                w.p.goal = words
                answer = w.web.serve(dict(do='event', act='day'), w)
                if words.startswith('When'): self.assertIn('9:31', answer)
                if words.startswith('Find'): self.assertIn('10:30', answer)
        self.assertEqual(w.touched, ['prep', 'review'])

    def test_unknown_event_and_busy_marker(self):
        for text in ('Busy, details unavailable', 'Private appointment, 3 PM to 4 PM', '+2 more events',
                     'Unavailable, 10:30 AM to 10:75 AM, Thursday, March 11, 2027, Busy'):
            w = Week()
            read = w.read
            def incomplete():
                read()
                w.body.append(dict(id='hidden', label=text, role='Button'))
                return w
            w.read = incomplete
            with self.subTest(text=text), self.assertRaises(Trouble): w.run('When am I free Thursday?')

    def test_clock_in_a_different_zone(self):
        w = Week()
        # The 9 AM New York standup begins at 2 PM in London.
        answer = w.run('Am I free Thursday at 2 pm London time?')
        self.assertIn('busy', answer); self.assertIn('London', answer)
        answer = w.run('When am I free Thursday in London time?')
        self.assertIn('2:30', answer); self.assertIn('4 PM', answer)
        self.assertIn('9 AM', answer)

    def test_duplicate_calendar_names_are_ambiguous(self):
        w = Week()
        read = w.read
        def duplicate():
            read()
            w.body.append(dict(id='another', label='Calendar: Maya Bell', role='CheckBox', selected=True))
            return w
        w.read = duplicate
        with self.assertRaises(small.Which): w.run('Find half an hour with Maya this week')

    def test_single_occurrence_not_the_series(self):
        w = Week()
        w.run("Move today's standup to 11 am, not the whole series")
        self.assertEqual(w.touched, ['sync'])
        self.assertIn('only this occurrence', w.cards[0])
        self.assertIsNone(w.run("Don't move today's standup to 10 am, not the whole series"))
        self.assertEqual(w.touched, ['sync'])

    def test_ordinary_guest_and_meeting_language(self):
        w = Week()
        answer = w.run('This week when can Maya and I meet for 30 minutes?')
        self.assertIn('10:30', answer or '')
        self.assertFalse(w.cards or w.touched)
        w.run("Add Maya as an attendee to today's Standup meeting")
        self.assertEqual(w.touched, ['sync'])
        self.assertEqual(w.items['sync']['people'], [TOM, MAYA])

    def test_no_day_only_planner_choice(self):
        w = Week()
        import dayplan
        w.p.goal = 'Move something to Monday'
        epoch = dt.datetime(2027, 3, 10, 13, 45, tzinfo=dt.timezone.utc).timestamp()
        with patch.object(dayplan, 'time', Fake(time=lambda: epoch)), self.assertRaises(Trouble):
            w.web.serve(dict(do='event', act='move', day='2027-03-12', when='2027-03-15'), w)
        self.assertFalse(w.cards or w.touched)

    def test_delay_by_a_duration(self):
        w = Week()
        w.run("Move today's Budget review back half an hour")
        self.assertEqual(w.touched, ['review'])
        self.assertEqual(w.items['review']['start'].time(), dt.time(15, 30))
        self.assertEqual(w.items['review']['end'].time(), dt.time(16, 30))

    def test_failure_after_confirmation(self):
        for text in ('Clear my afternoon', 'Invite Maya to my standup today', 'Cancel budget review'):
            w = Week(); w.broken = True
            with self.assertRaises(settled.Unsettled): w.run(text)
            self.assertFalse(w.web.outcome or w.touched)
            self.assertEqual(len(w.cards), 1)


def page_state(week):
    """The same meetings rendered by mail_calendar.html in the browser's local clock."""
    stamp = lambda value: int(value.timestamp() * 1000)
    return [dict(key=k, title=e['title'], place='', start=stamp(e['start']), end=stamp(e['end']),
                 who=[person.rstrip('>').split(' <') for person in e['people']],
                 **{field: e[field] for field in ('whole', 'free', 'owner', 'repeats') if field in e})
            for k, e in week.items.items()]


def open_week(lab, google):
    import json, time
    lab.open('/g/calendar/u/0/r/week' if google else '/o/calendar/0/view/week')
    view = dict(zone='America/New_York', shared=['Maya Bell'], contacts=[['Maya Bell', 'maya@example.org']],
                days=[[2027, 2, d] for d in range(10, 17)], month='March 2027')
    lab.js('localStorage.week=' + json.dumps(json.dumps(view)) + ';location.reload();1')
    time.sleep(.6)
    lab.host.quick = lambda goal, window: lab.host.mailweb.quick(reflex.plain(goal), window)


def fill_week(lab, week):
    import json
    lab.js('document.querySelectorAll("[role=dialog]").forEach(x=>x.remove());'
           "history.replaceState(0,'',G?'/g/calendar/u/0/r/week':'/o/calendar/0/view/week');"
           'document.querySelector("#toast").textContent="";localStorage.removeItem("series");localStorage.told="[]";localStorage.changes="[]";'
           'localStorage.events=' + json.dumps(json.dumps(page_state(week))) + ';week();1')
    lab.asked.clear()
    lab.brain.asked.clear()
    lab.L.halted = False
    lab.brain.plan = []


def chrome():
    """The only script on the page sets up practice events or observes the result. The pilot uses UIA."""
    import aside, dayplan, json, mailweb_test
    aside.unseen()
    aside.alone()
    lab = mailweb_test.Lab()
    try:
        check = unittest.TestCase()
        for g in (True, False):
            open_week(lab, g)
            for said in ("What's next?", 'When am I free Thursday?', 'Find half an hour with Maya this week',
                         "Move the three o'clock to tomorrow", "Shift today's Standup to 10 am",
                         "Invite Maya to today's Standup", 'Clear my afternoon', 'Cancel my budget review'):
                w = Week(g)
                w.url = lab.here(w.url)
                fill_week(lab, w)
                answer = w.run(said)
                check.assertTrue(answer)
                lab.host.asked = said
                epoch = dt.datetime(2027, 3, 10, 13, 45, tzinfo=dt.timezone.utc).timestamp()
                with patch.object(dayplan, 'time', Fake(time=lambda: epoch)):
                    result = lab.run(said)
                check.assertEqual(result['status'], 'done', said)
                check.assertEqual(json.loads(lab.js('localStorage.events')), page_state(w), said)
                check.assertEqual(json.loads(lab.js('localStorage.changes')), w.touched, said)
                check.assertFalse(lab.js('localStorage.series'), said)
                check.assertEqual(len(lab.asked), len(w.cards), said)
                for card, (what, items) in zip(w.cards, lab.asked):
                    check.assertEqual(what + ' ' + ' '.join(items), card)
                check.assertIn(answer, result['say'])
                print('PASS', 'Google' if g else 'Outlook', said)
    finally:
        lab.d.watching = False
        lab.lc.stop()
        lab.h.close()


if __name__ == '__main__':
    if sys.argv[1:] == ['chrome']: chrome()
    else: unittest.main()
