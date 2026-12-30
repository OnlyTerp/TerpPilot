"""Synthetic accessibility pages, transport and restart, no account, browser or desktop."""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

from here import ROOT, SCRATCH
sys.path.insert(0, ROOT)
import mailweb, pilot, sentproof, servers, settled, teamchat
from teamchat_test import Lines, TALKS


TEXT = 'arrive at the side entrance'
SUBJECT = 'Private design meeting'
ADDRESS = 'ana.ruiz@example.org'
ORDER = dict(do='chat', act='send', text=TEXT)


def host(folder, yes=True):
    me = Fake(guest=None, report='', waited=0, check=lambda: None, card={}, window=None, goal='send it', halted=False)
    h = Fake(data=Path(folder), terppilot=me, cards=[], order='send it', said='', asked='', log=lambda *a, **k: None, desktop=None)
    h.approve = lambda what, *a, **k: h.cards.append(what) or yes
    h.addons = dict(teamchat=teamchat.Teamchat(h), mailweb=mailweb.Mailweb(h))
    return h


def row(key, role, label, value='', **more):
    return dict(id=key, role=role, label=label, value=value, hint='', selected=False, enabled=True,
                web=True, focused=False, at=(230, 10, 330, 30)) | more


class Redraw(Lines):
    def click(self, r):
        if r['id'] == 'go box':
            self.moves.append(r['id'])
            self.typed.clear()  # loses the draft; somebody else's old words are still there
        else:
            super().click(r)


class Chat(Lines):
    pages = {'slack': ('https://app.slack.com/client/T1/C2', 'Ana Ruiz (DM) - Harbor - Slack', 'Message to Ana Ruiz'),
             'teams': ('https://teams.microsoft.com/v2/', 'Chat | Ana Ruiz | Microsoft Teams', 'Type a message'),
             'discord': ('https://discord.com/channels/@me/123', '@Ana Ruiz - Discord', 'Message @Ana Ruiz'),
             'whatsapp': ('https://web.whatsapp.com/', 'WhatsApp', 'Type a message to Ana Ruiz')}
    title = property(lambda self: self.pages[self.app][1])

    def __init__(self, app='slack', effect='sent'):
        super().__init__(TALKS(), 'Ana Ruiz')
        self.app, self.effect, self.url = app, effect, self.pages[app][0]
        self.number = 100000

    @property
    def body(self):
        rows = super().body
        next(r for r in rows if r['id'] == 'box')['label'] = self.pages[self.app][2]
        rows.insert(0, row('header', 'Text', 'Ana Ruiz'))
        out = []
        for r in rows:
            if r['id'].startswith('main ') and int(r['id'].split()[-1]):
                n = int(r['id'].split()[-1])
                if self.app == 'whatsapp':
                    if 'who' in r['id']:
                        out.append(dict(r, label='You:', hint=f'true_local_{self.number + n:016X}'))
                    if 'text' in r['id']:
                        out.extend([r, dict(r, id='at' + str(n), label='11:20 AM'),
                                    dict(r, id='tick' + str(n), role='Image', label='Pending' if self.effect == 'pending' else 'Sent')])
                    continue
                if 'text' in r['id']:
                    r['hint'] = f'message-body-{self.number + n}'
                    if self.effect == 'pending':
                        out.append(dict(r, id='p' + str(n), role='Image', label='Sending'))
            out.append(r)
        return out

    def click(self, r):
        super().click(r)
        if r['id'] != 'go box':
            return
        if self.effect == 'offline':
            raise ConnectionError('transport disappeared at send')
        if self.effect == 'kill':
            with open('service-count', 'ab') as f:
                f.write(b'1')
            os._exit(23)
        if self.effect == 'incoming':
            self.talks[self.open][1][-1] = ('Ana Ruiz', '11:20 AM', TEXT)
        if self.effect == 'redraw':
            self.talks[self.open][1].pop()


class Web:
    """A draft, Sent, an event editor and a calendar view in a tab strip. UI ids change on every redraw."""
    tap = True
    at = dict(window_id=1)
    title = ''
    lines = staticmethod(lambda r: r['id'] == 'editor')
    value_of = staticmethod(lambda r: r['value'])
    def __init__(self, h, google, calendar, effect='sent'):
        self.google, self.calendar, self.effect = google, calendar, effect
        self.home = ('https://calendar.google.com' if calendar else 'https://mail.google.com') if google else 'https://outlook.live.com'
        self.start = self.home + (('/calendar/u/0/r/week' if google else '/calendar/0/view/week') if calendar else ('/mail/u/0/#inbox' if google else '/mail/0/inbox'))
        self.url, self.writing, self.count, self.kept, self.draw = self.start, not calendar, 0, [], 0
        self.strip = []
        h.desktop = Fake(windows=lambda: [self.at], at=lambda x: self, go=self.visit)

    def tabs(self, hwnd):
        return [dict(id=n, selected=n == len(self.strip)) for n in range(len(self.strip) + 1)]

    def chord(self, keys):
        assert keys == 'ctrl+t'
        self.strip.append((self.url, self.writing))
        self.url, self.writing = 'about:blank', False

    def close_tab(self):
        self.url, self.writing = self.strip.pop()

    def visit(self, url):
        self.url, self.writing = url, 'eventedit?' in url or 'compose?' in url
        return self

    def steady(self):
        self.draw += 1
        return self
    read = steady

    @property
    def body(self):
        if self.writing and self.calendar:
            fields = [('Title', SUBJECT), ('Start date', 'Jan 12, 2035'), ('Start time', '10:00am'),
                      ('End date', 'Jan 12, 2035'), ('End time', '11:00am'), ('Location', '')]
            return [row(k, 'Edit', k, v) for k, v in fields] + [row('save', 'Button', 'Save')]
        if self.writing:
            return [row('to', 'Text', f'Ana Ruiz ({ADDRESS})'), row('subject', 'Edit', 'Subject', SUBJECT),
                    row('editor', 'Edit', 'Message body', TEXT, focused=True), row('send', 'Button', 'Send')]
        if self.calendar:
            return [row(i, 'Button', 'Today' if not i else 'Day') for i in range(7)] + [
                row((self.draw, n), 'Button', label, hint='event-' + ident) for n, (ident, label) in enumerate(self.kept)]
        if self.url.endswith(('#sent', 'sentitems')):
            return [r for n, (ident, label) in enumerate(self.kept) for r in (
                row((self.draw, n), 'DataItem', label, hint='message-' + ident), row('tick', 'CheckBox', 'Select'))] or [row('empty', 'Text', 'No messages matched your search.')]
        return [row('toast', 'StatusBar', 'Message sent')]

    def entry(self):
        if self.calendar:
            return (f'10am to 11am, {SUBJECT}, Robin Vale, No location, January 12, 2035' if self.google else
                    f'{SUBJECT}, 10:00 AM to 11:00 AM, Friday, January 12, 2035, By Robin Vale, Busy')
        return f'To: Ana Ruiz ({ADDRESS})' + (f' , {SUBJECT}, 3:00 PM, {TEXT}' if self.google else f' {SUBJECT} 3:00 PM {TEXT}')

    def click(self, r):
        assert self.writing and r['id'] in ('send', 'save')
        self.count += 1
        self.writing, self.url = False, self.start
        if self.effect == 'offline':
            raise ConnectionError('lost the response')
        if self.effect != 'redraw':
            label = self.entry()
            if self.effect == 'wrong':
                label = label.replace(ADDRESS, 'other@example.org').replace('11am', '12pm').replace('11:00 AM', '12:00 PM')
            self.kept.insert(0, (str(200000 + self.count), label))


class Receipt(unittest.TestCase):
    def setUp(self):
        self.folder = self.enterContext(tempfile.TemporaryDirectory(dir=SCRATCH))
        self.host = host(self.folder)
        self.chat = self.host.addons['teamchat']
        self.enterContext(patch.object(teamchat, 'WAIT', .001))
        self.enterContext(patch.object(teamchat.proof.Press, 'GRACE', 0))

    def test_old_echo_does_not_count(self):
        w = Redraw(TALKS(), 'Ana Ruiz')
        result = ''
        try:
            result = self.chat.serve(dict(do='chat', act='send', text='hi'), w)
        except (pilot.Stop, teamchat.Trouble, settled.Unsettled) as problem:
            result = str(problem)
        self.assertEqual((w.moves.count('go box'), w.sent), (1, []))
        self.assertNotIn('Sent to', result)
        self.assertIn('not sure', result.lower())

    def test_own_new_message_or_no_claim(self):
        for app in Chat.pages:
            for effect in ('sent', 'refused', 'offline', 'redraw', 'pending'):
                with self.subTest(app=app, effect=effect), tempfile.TemporaryDirectory(dir=self.folder) as folder:
                    h, w = host(folder, effect != 'refused'), Chat(app, effect)
                    step = sentproof.bind(ORDER, 'attempt-1')
                    if effect == 'redraw':
                        w.talks[w.open][1].append(('Robin Vale', '11:20 AM', TEXT))
                    if effect == 'sent':
                        self.assertIn('Sent to', h.addons['teamchat'].serve(step, w))
                    else:
                        with self.assertRaises(pilot.No if effect == 'refused' else settled.Unsettled):
                            h.addons['teamchat'].serve(step, w)
                    status = 'seen' if effect == 'sent' else 'absent' if effect == 'refused' else 'unknown'
                    restarted = host(folder)
                    result = sentproof.lookup(restarted, step.fingerprint, w)
                    self.assertEqual(status, result.status)
                    with self.assertRaises(settled.Unsettled):
                        restarted.addons['teamchat'].serve(step, w)
                    self.assertEqual(w.moves.count('go box'), int(effect != 'refused'))
                    self.assertEqual(restarted.cards, [])
                    if effect in ('sent', 'pending'):
                        self.assertTrue(result.id)
                    if effect == 'pending':
                        w.effect, w.number = 'sent', 999999
                        with self.assertRaises(settled.Unsettled):
                            sentproof.answer(restarted, w)
                        w.number = 100000
                        mail = restarted.addons['mailweb']
                        self.assertIn('Yes', mail.serve(mail.quick('did that go out', w), w))
                        self.assertEqual(len(w.sent), 1)
                    if effect == 'sent':
                        h.order = 'send that again'
                        h.addons['teamchat'].serve(sentproof.bind(ORDER, 'attempt-2'), w)
                        self.assertEqual([s[2] for s in w.sent], [TEXT, TEXT])
                        self.assertEqual(len(h.cards), 2)
                        self.assertIn('another copy', h.cards[1])
                        self.assertNotEqual(result.id, sentproof.lookup(h).id)

    def test_incoming_and_new_intent(self):
        w = Chat(effect='incoming')
        with self.assertRaises(settled.Unsettled):
            self.chat.serve(ORDER, w)
        other = host(self.folder, False)
        with self.assertRaises(pilot.No):
            other.addons['teamchat'].serve(ORDER, w)
        self.assertIn('may still arrive', other.cards[0])
        self.assertEqual(len(w.sent), 1)
        self.assertIn('did not send', sentproof.answer(other, w))

    def test_crash_right_after_press(self):
        result = subprocess.run([sys.executable, str(Path(__file__).resolve()), '--crash'], cwd=self.folder,
                                shell=False, timeout=12, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        self.assertEqual(result.returncode, 23)
        self.assertEqual((Path(self.folder) / 'service-count').read_bytes(), b'1')
        step = sentproof.bind(ORDER, 'killed')
        self.assertEqual(sentproof.lookup(self.host, step.fingerprint).status, 'unknown')
        page = Chat()
        page.talks[page.open][1].append(('Robin Vale', '11:20 AM', TEXT))
        with self.assertRaises(settled.Unsettled):
            self.chat.serve(step, page)
        with self.assertRaises(settled.Unsettled):
            sentproof.answer(self.host, page)
        self.assertEqual(page.sent, [])

    def test_invitation_only_proves_own_response_not_delivery(self):
        class Invite(Web):
            @property
            def body(self):
                rows = [row('reply', 'Button', 'Reply')]
                if not self.count:
                    return rows + [row(n, 'Button', name) for n, name in enumerate(['Yes', 'No', 'Maybe'] if self.google else ['Accept', 'Decline', 'Tentative'])]
                answer = 'You replied Yes' if self.google else 'You accepted this meeting'
                if self.effect == 'wrong':
                    answer = 'You replied No' if self.google else 'You declined this meeting'
                return rows + [row('status', 'Text', answer if self.effect != 'redraw' else 'Response sent')]
            def click(self, r):
                self.count += 1
        for google in (True, False):
            for effect in ('redraw', 'wrong', 'sent'):
                with self.subTest(google=google, effect=effect), tempfile.TemporaryDirectory(dir=self.folder) as folder:
                    h = host(folder)
                    w = Invite(h, google, False, effect)
                    m = h.addons['mailweb']
                    m.wait = lambda w, test, *a: test(w.steady())
                    m.sender_of = lambda w, whole: ('Ana Ruiz', ADDRESS)
                    m.subject = lambda w: 'Invitation: ' + SUBJECT
                    if effect == 'sent':
                        answer = m.invite(dict(answer='accept'), w)
                        self.assertIn('verified your response', answer)
                        self.assertIn('not delivery', answer)
                    else:
                        with self.assertRaises(settled.Unsettled):
                            m.invite(dict(answer='accept'), w)
                    self.assertEqual(sentproof.lookup(h).status, 'seen' if effect == 'sent' else 'unknown')
                    self.assertEqual(w.count, 1)
                    self.private(h)

    def test_sent_addresses_and_blank_forward(self):
        for google in (True, False):
            w = Web(self.host, google, False)
            sent = mailweb.base(w.url) + ('#sent' if google else 'sentitems')
            for body in (TEXT, ''):
                label = w.entry().replace(') ', '), Pat Vale (pat@example.org) ').replace(TEXT, body).rstrip()
                self.assertEqual(mailweb.sent_mail(sent, label), ((mailweb.base(w.url), [ADDRESS, 'pat@example.org']), body, SUBJECT))

    def test_web(self):
        for google in (True, False):
            for calendar in (False, True):
                for effect in ('sent', 'refused', 'redraw', 'offline', 'wrong', 'interface'):
                    with self.subTest(google=google, calendar=calendar, effect=effect), tempfile.TemporaryDirectory(dir=self.folder) as folder:
                        h = host(folder, effect != 'refused')
                        w = Web(h, google, calendar, effect)
                        mail = h.addons['mailweb']
                        mail.wait = lambda w, test, *a: test(w.steady())
                        if effect == 'redraw':
                            w.kept.append(('543210', w.entry()))
                        action = dict(do='event', title=SUBJECT, when='2035-01-12 10:00', minutes=60) if calendar else dict(do='mail', act='send')
                        if effect == 'interface':
                            w.writing = True
                            action = sentproof.interface(dict(do='click'), w, w.body[-1])
                        step = sentproof.bind(action, 'try-1')
                        with patch.object(mailweb.page, 'tabs', w.tabs), patch.object(mailweb.page, 'address', lambda hwnd: w.url):
                            if effect in ('sent', 'interface'):
                                self.assertIn('calendar' if calendar else 'Sent to', mail.serve(step, w))
                                self.assertEqual(len(w.kept), 1)
                                self.assertEqual(sentproof.lookup(h).id, w.kept[0][0])
                                w.writing = not calendar or effect == 'interface'
                                mail.serve(sentproof.bind(action, 'try-2'), w)
                                self.assertEqual(len(w.kept), 2)
                                self.assertEqual(len(h.cards), 2)
                                self.assertIn('another copy', h.cards[-1])
                            else:
                                with self.assertRaises(pilot.No if effect == 'refused' else settled.Unsettled):
                                    mail.serve(step, w)
                            status = 'seen' if effect in ('sent', 'interface') else 'absent' if effect == 'refused' else 'unknown'
                            self.assertEqual(sentproof.lookup(h, step.fingerprint, w).status, status)
                            w.writing = not calendar or effect == 'interface'
                            with self.assertRaises(settled.Unsettled):
                                mail.serve(step, w)
                            self.assertEqual(w.count, 2 if status == 'seen' else int(status != 'absent'))
                            self.private(h)

    def private(self, h):
        data = (h.data / sentproof.BOOK).read_bytes()
        for word in (TEXT, SUBJECT, ADDRESS, 'Ana Ruiz', 'Robin Vale'):
            self.assertNotIn(word.encode(), data)

    def test_abbreviated_sent_row_needs_its_own_open_message(self):
        class Snippet(Web):
            detail = False
            def entry(self):
                preview = super().entry().replace(f' ({ADDRESS})', '').replace(TEXT, TEXT[:9] + '...')
                return preview.replace(TEXT[:9], 'unrelated') if self.effect == 'different opening' else preview
            @property
            def body(self):
                if self.detail:
                    target = ADDRESS if self.effect != 'wrong' else 'wrong@example.org'
                    if self.google:
                        date = {'yesterday': 'Yesterday', 'other time': '3:30 PM'}.get(self.effect, '3:00 PM')
                        author = 'someone@example.org' if self.effect == 'incoming' else 'me@example.org'
                        return [row('title', 'Text', SUBJECT), row('author', 'Text', f'me <{author}>'),
                                row('time', 'Text', date), row('to', 'Text', f'to Ana Ruiz ({target})'),
                                row('reply', 'Button', 'Reply'), row('content', 'Text', TEXT), row('reply2', 'Hyperlink', 'Reply')]
                    return [row('title', 'Header', SUBJECT), row('to', 'Text', f'To: Ana Ruiz ({target})'),
                            row('reply', 'Button', 'Reply'), row('content', 'Document', 'Message body', TEXT)]
                return [dict(r, hint='') for r in super().body]
            def click(self, r):
                if r['role'] == 'DataItem':
                    self.detail = True
                    if self.google:
                        self.title = SUBJECT + ' - me@example.org - Gmail'
                    self.url = self.url.replace('#sent', '#inbox') + ('/' if self.google else '/id/') + 'AAMk99881'
                else:
                    super().click(r)
            def close_tab(self):
                self.detail = False
                super().close_tab()
        for google in (True, False):
            for effect in ('sent', 'wrong', 'yesterday', 'other time', 'different opening', 'incoming') if google else ('sent', 'wrong'):
                with self.subTest(google=google, effect=effect), tempfile.TemporaryDirectory(dir=self.folder) as folder:
                    h = host(folder)
                    w = Snippet(h, google, False, effect)
                    mail = h.addons['mailweb']
                    mail.wait = lambda w, test, *a: test(w.steady())
                    step = dict(do='mail', act='send')
                    with patch.object(mailweb.page, 'tabs', w.tabs), patch.object(mailweb.page, 'address', lambda hwnd: w.url):
                        if effect == 'sent':
                            self.assertIn('Sent to', mail.serve(step, w))
                            self.assertEqual(sentproof.lookup(h).id, 'AAMk99881')
                        else:
                            with self.assertRaises(settled.Unsettled):
                                mail.serve(step, w)
                    self.assertEqual(w.count, 1)
                    self.assertEqual(w.strip, [])

    def test_interface_keyboard_and_forget(self):
        w = Chat()
        w.typed['box'] = TEXT
        self.chat.serve(sentproof.interface(dict(do='click'), w, w.body[-1]), w)
        self.assertEqual(len(w.sent), 1)
        self.private(self.host)
        sentproof.forget(self.host.data, 0)
        self.assertEqual(sentproof.lookup(self.host).status, 'unknown')
        m = Web(self.host, True, False)
        self.assertEqual(sentproof.interface(dict(do='key', keys='ctrl+enter'), m, None)['act'], 'send')

    def test_planner_cannot_overrule_missing_proof(self):
        from injection_test import Page, Rig
        for mode in ('skill', 'click', 'key'):
            with self.subTest(mode=mode):
                c = Chat()
                c.typed['box'] = TEXT
                rows = [dict(r, id=i, focused=r['id'] == 'box') for i, r in enumerate(c.body, 1)]
                w = Page(*rows, title=c.title, url=c.url)
                w.click = lambda r: (w.did.append('pressed'), w.cursor().update(value=''))
                step = dict(skill=ORDER, click=dict(do='click', id=len(rows)), key=dict(do='key', keys='enter'))[mode]
                rig = Rig(w, [step, step, dict(do='done', say='Sent to Ana.')], 'Send it', parts={'teamchat': self.chat})
                self.assertEqual((rig.reply['status'], w.did), ('unproven', ['pressed']), (mode, rig.reply))
                self.assertIn('not sure', rig.reply['say'])
                self.assertNotIn('Sent to', rig.reply['say'])

    def test_optimistic_bubble_taken_back(self):
        class Temporary(Chat):
            reads = 0
            def steady(self):
                if self.sent:
                    self.reads += 1
                    if self.reads == 2:
                        self.effect = 'pending'
                return self
        w = Temporary()
        with patch.object(teamchat, 'WAIT', .12), patch.object(teamchat.proof.Press, 'GRACE', .08), self.assertRaises(settled.Unsettled):
            self.chat.serve(ORDER, w)
        self.assertEqual(sentproof.lookup(self.host).status, 'unknown')
        self.assertEqual(len(w.sent), 1)

    def test_no_claim_without_send(self):
        from injection_test import Page, Rig
        w = Page(row(1, 'Edit', 'Message to Ana Ruiz'), title=Chat().title, url=Chat().url)
        rig = Rig(w, [dict(do='answer', say='I sent your message to Ana.')], 'Send Ana my message', parts={'teamchat': self.chat})
        self.assertNotIn('I sent', rig.reply['say'], rig.reply)
        self.assertEqual(w.did, [])

    def test_a_question_about_a_mail_that_is_there_is_answered(self):
        page = Fake(url='https://mail.google.com/mail/u/0/#inbox/abc')
        for goal, say in (('When was this sent?', 'It was sent on Tuesday at 9.'), ('Who sent this?', 'Sent by Tom Reed, to you and Kim.'),
                          ('Summarize this thread', 'The invoice question is open. The mail was sent by Lena yesterday.')):
            self.assertEqual(sentproof.unsupported(say, page, '', goal), '', goal)
        for goal, say in (('Send it', 'I sent it.'), ('Reply that Friday works', 'Done, sent.'), ('Did that go out?', 'Yes, it was sent.'), ('Did you send it?', 'Yes, it was sent.'),
                          ('Read this and answer that I agree', 'Sent to Ana.'), ('', 'It was sent.')):
            self.assertEqual(sentproof.unsupported(say, page, '', goal), sentproof.UNKNOWN, goal)

    def test_private_window_does_not_send_or_keep_a_receipt(self):
        import sent
        w = Chat()
        with patch.object(sent.BOOK, 'here', lambda: True), self.assertRaises(teamchat.Trouble):
            self.chat.serve(ORDER, w)
        self.assertEqual(list(self.host.data.iterdir()), [])
        self.assertEqual(w.sent, [])

    def test_bound_action_survives_worker_and_one_reservation_wins(self):
        import door
        step = sentproof.bind(ORDER, 'intent-id')
        w = Chat()
        door.step(self.host, self.chat, step, w, lambda: False)
        got = sentproof.lookup(self.host, sentproof.fingerprint('intent-id'))
        self.assertEqual((got.status, got.id), ('seen', '100001'))
        self.assertEqual(len(w.sent), 1)
        with self.assertRaises(settled.Unsettled):
            door.step(self.host, self.chat, step, w, lambda: False)
        other = Chat()
        def competing_card(*args):
            self.host.approve = lambda *a: True
            self.chat.serve(sentproof.bind(ORDER, 'later-intent'), w)
            return True
        self.host.approve = competing_card
        with self.assertRaises(settled.Unsettled):
            self.chat.serve(sentproof.bind(ORDER, 'simultaneous-intent'), other)
        self.assertEqual((len(w.sent), len(other.sent)), (2, 0))

    def test_bulk_counts_each_result_and_stops_at_unknown(self):
        import bulk
        h = self.host
        h.push = lambda **kw: None
        me = h.terppilot
        me.first, me.began, me.touch, me.risk = 0, time.perf_counter(), lambda x: None, lambda *a: 'Send'
        class ListChat(Chat):
            tabs = []
            def his(self, r): return False
            def point(self, r): return (599, 537)
            def tap(self, *args): self.click(self.body[-1])
            def click(self, r):
                if self.sent:
                    self.effect = 'offline'
                super().click(r)
        w = ListChat()
        b = bulk.Bulk(h)
        def rows(step):
            items = [dict(parts=(name,)) for name in ('First', 'Second', 'Third')]
            b.total = len(items)
            b.ask_all('Send these messages', items, ['Send now'])
            for item in items:
                b.ahead(item['parts'][0])
                w.typed['box'] = item['parts'][0]
                button = w.body[-1]
                b.gate(item, button)
                b.tap(button)
                b.ended(item['parts'][0], '', 2)
        b.press = rows
        batch = sentproof.bind(dict(do='each', id=1), 'same-batch')
        with self.assertRaisesRegex(settled.Unsettled, '1 sent, 1 not sent, 1 not sure'):
            b.serve(batch, w)
        self.assertEqual([s[2] for s in w.sent], ['First', 'Second'])
        self.assertEqual(sentproof.lookup(h).status, 'unknown')
        self.assertIn('Send these messages', h.cards)
        me.began += 1
        with self.assertRaises(settled.Unsettled):
            b.serve(batch, w)
        self.assertEqual(len(w.sent), 2)
        self.assertEqual(sentproof.lookup(h, sentproof.item(batch.fingerprint, 1)).status, 'seen')
        self.assertEqual(sentproof.lookup(h, sentproof.item(batch.fingerprint, 2)).status, 'unknown')
        me.began += 1
        h.approve = lambda *a, **k: False
        with self.assertRaises(pilot.No):
            b.serve(dict(do='each', id=1), w)
        self.assertIn('0 sent, 3 not sent, 0 not sure', me.report)
        self.assertEqual(len(w.sent), 2)

    def test_unwritable_book(self):
        (self.host.data / sentproof.BOOK).mkdir()
        w = Chat()
        with self.assertRaises(teamchat.Trouble):
            self.chat.serve(ORDER, w)
        self.assertEqual(w.moves, [])

    def test_connector_mixed_results_and_held_items_never_prove_delivery(self):
        for data in (dict(message=dict(status='sent', id='M8156'), status='queued'),
                     dict(message=dict(status='sent', id='M8156'), success=False),
                     dict(message=dict(status='sent', id='M8156'), errors=['network']),
                     dict(id='M8156', status='sent', labelIds=['DRAFT']),
                     dict(id='M8156', status='sent', scheduled=True),
                     dict(id='M8156', status='sent', isDraft=True),
                     dict(id='M8156', status='sent', sent=False)):
            with self.subTest(data=data):
                self.assertFalse(servers.receipt(dict(structuredContent=data), 'message', {})[1])
        self.assertEqual(servers.delivery('get_reply', {}), '')
        self.assertEqual(servers.delivery('events.insert', {}), 'calendar')
        self.assertEqual(servers.delivery('chat.postMessage', {}), 'message')
        self.assertEqual(servers.delivery('mail.messages.send', {}), 'message')

    def test_browser_child_text_is_not_another_message_or_event(self):
        class Chrome(Chat):
            @property
            def body(self):
                out = []
                for r in super().body:
                    if r['id'] == 'box':
                        out.extend([row('attach', 'Button', 'Attach', at=(230, 460, 270, 485)),
                                    row('plus', 'Text', '+', at=(232, 462, 265, 480))])
                    if r['id'] == 'main at 1':
                        out.extend([dict(r, label='Today at 11:20:07 AM', value='https://studio.slack.com/archives/D0145/p173521064000100'),
                                    dict(r, id='time', role='Text')])
                    else:
                        out.append(dict(r, hint='') if r['id'] == 'main text 1' else r)
                return out
        w = Chrome()
        self.chat.serve(ORDER, w)
        self.assertEqual(sentproof.lookup(self.host).id, 'p173521064000100')
        import datetime as dt
        e = dict(title=SUBJECT, start=dt.datetime(2035, 1, 12, 10), end=dt.datetime(2035, 1, 12, 11), whole=False)
        label = Web(self.host, True, True).entry()
        rows = [row('parent', 'Button', label, hint='event-540092'), row('child', 'Text', label)]
        import dayplan
        page = Fake(body=rows, url='https://calendar.google.com/calendar/u/0/', loading=lambda: False, asks='')
        self.assertEqual(mailweb.Mailweb.saved_rows(page, e), [('540092', label)])
        self.assertEqual([r['id'] for r, _ in dayplan.Week(page).entries], ['parent'])

    def test_whatsapp_heading_spans_composer_and_send_button(self):
        for label, expected in [('Ana Ruiz', True), ('Somebody else', False)]:
            w = Chat('whatsapp')
            heading = row('heading', 'Text', label, at=(116, 195, 628, 223))
            body = [heading, row('author', 'Text', 'Ana Ruiz:', at=(116, 242, 186, 260)),
                    row('message', 'Text', 'Ana Ruiz', at=(116, 276, 302, 294)),
                    row('box', 'Edit', 'Type a message to Ana Ruiz', at=(116, 344, 570, 399)),
                    row('send', 'Button', 'Send', at=(570, 344, 618, 366))]
            page = Fake(title=w.title, url=w.url, body=body)
            self.assertEqual(bool(teamchat.View('whatsapp', page).here), expected)

    def test_grouped_discord_posts_have_one_sender_heading(self):
        class Grouped(Chat):
            @property
            def body(self):
                rows = []
                for r in super().body:
                    if r['id'] not in ('main who 2', 'main at 2'):
                        rows.append(r)
                    if r['id'].startswith('main text'):
                        rows.append(dict(r, role='Group', label='Reactions', hint='', id='react-' + r['id']))
                return rows
        w = Grouped('discord')
        self.chat.serve(ORDER, w)
        before = sentproof.lookup(self.host)
        self.chat.serve(ORDER, w)
        self.assertEqual([s[2] for s in w.sent], [TEXT, TEXT])
        self.assertEqual((before.id, sentproof.lookup(self.host).id), ('100001', '100002'))

    def test_calendar_requires_the_original_rows_and_an_own_valid_day(self):
        import datetime as dt
        m = self.host.addons['mailweb']
        w = Web(self.host, False, True)
        e = dict(title=SUBJECT, start=dt.datetime(2035, 1, 12, 10), end=dt.datetime(2035, 1, 12, 11), whole=False)
        valid = w.entry()
        for label in (valid.replace('Friday', 'Tuesday'), valid.replace('10:00 AM', '22:00 AM'),
                      valid + ', Calendar: Workshop', valid + ', Cancelled'):
            with self.subTest(label=label):
                w.kept = [('900999', label)]
                self.assertFalse(m.wait(w, lambda page: m.reads_back(page, e, []), 0))
        w.kept = [('900998', valid)]
        before = m.saved_rows(w, e)
        w.kept = [('900996', valid), ('900997', valid)]
        self.assertFalse(m.reads_back(w, e, before))
        w.kept = [('900998', valid), ('900997', valid)]
        self.assertEqual(m.reads_back(w, e, before), ('900997', valid))

    def test_no_offline_promotion(self):
        class Disconnected(Chat):
            @property
            def body(self):
                return super().body + ([row('connection', 'Alert', 'Offline')] if self.sent else [])
        w = Disconnected(effect='pending')
        with self.assertRaises(settled.Unsettled):
            self.chat.serve(ORDER, w)
        w.effect = 'sent'
        self.assertEqual(sentproof.lookup(self.host, window=w).status, 'unknown')
        self.assertEqual(len(w.sent), 1)

    def test_different_conversation_cannot_inherit_a_press(self):
        w = Chat()
        w.typed['box'] = TEXT
        bound = sentproof.bind(dict(do='key', keys='enter'), 'raw')
        with self.assertRaises(teamchat.Trouble):
            sentproof.interface(bound, w, None)       # no focused conversation editor
        w.typed.clear()
        with self.assertRaises(teamchat.Trouble):
            sentproof.interface(dict(do='click'), w, w.body[-1])
        self.assertFalse(w.sent)

    def test_connector(self):
        calls = []
        answer = {}
        def request(method, args, timeout, check):
            calls.append(args['name'])
            return dict(structuredContent=answer)
        run = Fake(ask=request, alive=True, stale=False, tools={})
        server = Fake(name='workmail', own={'workmail'}, run=run, up=True)
        self.enterContext(patch.object(servers.gaming, 'playing_now', lambda: False))
        with patch.object(servers.parts, 'now', lambda: {}):
            s = self.host.addons['servers'] = servers.Servers(self.host)
        s.all = {'workmail': server}
        s.pick = lambda *a: ([server], [])
        for name in ('sendMail', 'get_message', 'create_event', 'chat.postMessage'):
            run.tools[name] = dict(name=name, inputSchema={'type': 'object', 'properties': {}})
        action = dict(do='tool', name='sendMail', args=dict(to=ADDRESS, subject=SUBJECT, body=TEXT))
        for n, a in enumerate((dict(text='sent'), dict(id='18e05ef465d920aa', status='queued'), dict(id='mail8372', status='sent', to='wrong@example.org'))):
            answer = a
            with self.assertRaises(settled.Unsettled):
                s.serve(sentproof.bind(action, str(n)), None)
        self.assertEqual(calls, ['sendMail'] * 3)
        self.assertEqual(sentproof.lookup(self.host, sentproof.fingerprint('1')).status, 'unknown')
        answer = dict(id='18e05ef465d920aa', labelIds=['SENT'])
        s.yes[servers.known(server, run.tools['get_message'])] = time.monotonic() + 20
        got = sentproof.lookup(self.host, sentproof.fingerprint('1'))
        self.assertEqual(got.status, 'seen', (got, calls, servers.toolrisk.why(run.tools['get_message'], dict(id=got.id), server.own)))
        self.assertEqual(calls[-1], 'get_message')
        answer = dict(id='mail8375', labelIds=['SENT'])
        self.assertIn('verified', s.serve(sentproof.bind(action, '4'), None))
        with self.assertRaises(settled.Unsettled):
            s.serve(sentproof.bind(action, '4'), None)
        self.assertEqual(calls.count('sendMail'), 4)
        answer = dict(id='event8376', status='confirmed', start='10am', end='11am')
        self.assertIn('calendar', s.serve(dict(do='tool', name='create_event', args=dict(title=SUBJECT, start='10am', end='11am')), None))
        answer = dict(ok=True, channel='C45', ts='1234567890.654321', message=dict(user='U9', text=TEXT, ts='1234567890.654321'))
        self.assertIn('verified', s.serve(dict(do='tool', name='chat.postMessage', args=dict(channel='C45', text=TEXT)), None))
        self.private(self.host)


if __name__ == '__main__':
    if sys.argv[1:] == ['--crash']:
        host(Path.cwd()).addons['teamchat'].serve(sentproof.bind(ORDER, 'killed'), Chat(effect='kill'))
    else:
        result = unittest.main(verbosity=2, exit=False).result
        os._exit(not result.wasSuccessful())    # injection_test's simulated planner has worker threads
