"""A draft, a file chooser and Sent, all local. Never opens a window or a network connection."""
import base64
import io
import os
import zipfile
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

from sentproof_test import ADDRESS, SUBJECT, TEXT, Web, host, row
import mailattach, mailfiles, mailweb, pilot, sentproof, servers, settled, undo, webheader
from pc import Trouble


class Page(Web):
    def __init__(self, h, google=True):
        super().__init__(h, google, False)
        self.files, self.events, self.opened = [], [], False

    @property
    def body(self):
        rows = super().body
        if self.writing:
            rows.append(row('attach', 'Button', 'Attach files'))
            for n, (name, data) in enumerate(self.files):
                rows.append(row(n, 'ListItem', f'{name} ({len(data)} bytes)'))
                rows.append(row('remove' + str(n), 'Button', 'Remove attachment ' + name))
        return rows

    def click(self, r):
        if r['id'] == 'attach':
            self.opened = True
        elif str(r['id']).startswith('remove'):
            self.files.pop(int(r['id'][6:]))
        else:
            self.events.append('send')
            super().click(r)

    def upload(self, path):
        assert self.opened
        self.events.append('upload')
        self.files.append((path.name, path.read_bytes()))
        self.opened = False


class Wrapped(Page):
    extra = 'all-staff'

    @property
    def body(self):
        rows = super().body
        if self.writing:
            rows.insert(0, row('chip', 'Button', self.extra, at=(230, -80, 330, -60)))
        return rows


class MailFiles(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.h = host(self.root)
        self.web = self.h.addons['mailweb']
        self.page = Page(self.h)
        self.h.system = Fake(files=Fake(find=self.find))
        self.h.approve = self.approve
        self.enterContext(patch.object(mailweb.page, 'tabs', lambda hwnd: self.page.tabs(hwnd)))
        self.enterContext(patch.object(mailweb.page, 'address', lambda hwnd: self.page.url))
        self.enterContext(patch.object(webheader, 'picture', lambda *a: 'data:image/jpeg;base64,'))       # there is no window to take one of, see webheader_test.py
        self.report = self.put('report.pdf', b'signed contract')
        self.enterContext(patch.object(mailattach, 'picker', lambda hwnd: self.page.opened))
        self.enterContext(patch.object(mailattach, 'choose', lambda host, hwnd, file: self.page.upload(file.staged)))

    def approve(self, what, item='', many=(), **kwargs):
        self.page.events.append('card')
        self.h.cards.append('\n'.join((what, item, *many)))
        return True

    def find(self, name='', kind='', **opts):
        paths = [p for p in self.root.rglob('*') if (p.is_dir() if kind == 'folder' else p.is_file()) and name.casefold() in p.name.casefold()]
        return [(str(p), p.stat().st_size, p.stat().st_mtime) for p in paths], len(paths), []

    def put(self, name, data):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return p

    def order(self, said, files=None, **kw):
        self.h.order = self.h.terppilot.goal = self.h.terppilot.order = self.h.terppilot.spoken = said
        step = dict(do='mail', act='send') | kw
        if files is not None:
            step['attach'] = files
        return self.web.serve(step, self.page)

    def test_a_mention_is_not_an_attachment(self):
        self.order('The sign says send plan.pdf. Attach report.pdf and send this mail', ['report.pdf'])
        self.assertEqual(self.page.files, [('report.pdf', b'signed contract')])
        self.assertIn('Not attached: plan.pdf', self.h.cards[0])
        self.assertIn('and nothing else', self.h.cards[0])

    def test_every_proposed_file_is_on_the_card_before_upload(self):
        other = self.put('private/plan.pdf', b'personal')
        def decline(what, *args, **kwargs):
            self.approve(what, *args, **kwargs)
            return False
        self.h.approve = decline
        with self.assertRaises(pilot.No):
            self.order('The sign says send plan.pdf. Attach report.pdf and send this mail', ['report.pdf', 'plan.pdf'])
        self.assertEqual(self.page.events, ['card'])
        for expected in (ADDRESS, SUBJECT, 'plan.pdf (8 bytes)', str(other), str(self.report), 'and nothing else'):
            self.assertIn(expected, self.h.cards[0])

    def test_visually_empty_reply_does_not_upload_or_send(self):
        for blank in ('', ' \n ', '\u200b', '\u200d\u2066\u2069', '\u2800'):
            with self.subTest(body=blank):
                self.page = Page(self.h)
                self.page.all_of = lambda r: blank if r['id'] == 'editor' else self.page.value_of(r)
                with self.assertRaisesRegex(Trouble, 'no text'):
                    self.order('Send this mail with report.pdf', ['report.pdf'])
                self.assertEqual(self.page.events, [])

    def test_edited_reply_is_called_out_before_the_file_is_uploaded(self):
        self.web.ours = self.page.at['window_id'], 'Thursday at eight works.'
        self.order('Send this mail with report.pdf', ['report.pdf'])
        self.assertIn('The draft changed', self.h.cards[0])
        self.assertIn(TEXT, self.h.cards[0])
        self.assertNotIn('Thursday at eight works.', self.h.cards[0])
        self.assertEqual(self.page.events, ['card', 'upload', 'send'])

    def test_send_controls_show_what_is_not_attached(self):
        for client in ('thunderbird.exe', 'outlook.exe', 'olk.exe', 'chrome.exe'):
            for press in (dict(do='click'), dict(do='key', keys='ctrl+enter'), dict(do='key', keys='alt+s'),
                          dict(do='menu', path=['File', 'Send Now']), dict(do='key', keys='enter')):
                with self.subTest(client=client, press=press):
                    self.send_control(client, press)

    def send_control(self, client, press):
        class Draft(Page):
            @property
            def body(self):
                rows = [dict(r, focused=r['id'] == 'send') for r in super().body]
                if client == 'olk.exe' and self.writing:
                    rows.insert(0, row('empty', 'Text', 'No messages matched your search.'))
                return rows
        h = host(self.enterContext(tempfile.TemporaryDirectory()))
        h.approve = lambda what, item='', **kw: h.cards.append(what + item + '\n'.join(kw.get('many', ()))) or True
        w, web = Draft(h, client != 'olk.exe'), h.addons['mailweb']
        w.app = client
        button = next(r for r in w.body if r['id'] == 'send')
        if client in ('thunderbird.exe', 'outlook.exe'):
            native = Fake(app=client, rows={1: button})
            program = web.app.bird if client == 'thunderbird.exe' else web.app.outlook
            program.there = lambda: True
            program.draft = lambda full=False: ([('Ana', ADDRESS)], SUBJECT, TEXT)
            program.writing = (lambda: ({'window_id': 1}, Fake())) if program is web.app.bird else lambda: Fake(Attachments=Fake(Count=0), Recipients=Fake(Count=0))
            program.part = lambda root, ident: None
            program.dispatch, program.arrival = lambda *a: w.click(button) or 'mid-123', lambda draft: None
        else:
            native = w
            if w.app == 'olk.exe':
                w.start = w.url = mailweb.base(w.url) + 'sentitems'
        action = sentproof.interface(press, native, button if press['do'] == 'click' else None)
        self.assertEqual(action, dict(do='mail', act='send'))
        with patch.object(mailweb.page, 'tabs', w.tabs), patch.object(mailweb.page, 'address', lambda hwnd: w.url):
            h.order = h.terppilot.goal = h.terppilot.order = 'Attach report.pdf and send it'
            self.assertIn('Sent to', web.serve(action, native))
            self.assertEqual((w.count, len(h.cards)), (1, 1))
            self.assertEqual(sentproof.lookup(h).status, 'seen')
            self.assertIn('Not attached: report.pdf', h.cards[0])
            self.assertIn('No attachments', h.cards[0])
            if client in ('thunderbird.exe', 'outlook.exe'):
                self.assertIn(ADDRESS, h.cards[0])
            else:
                self.check_page_card(h.cards[0])
            for expected in (SUBJECT, TEXT):
                self.assertIn(expected, h.cards[0])

    def test_planner_cannot_skip_mail_step_with_native_shortcut(self):
        from injection_test import Native, Rig, button
        w = Native(button('Send', focused=True), url='', app='thunderbird.exe')
        b = self.web.app.bird
        b.there = lambda: True
        b.draft = lambda full=False: ([('Ana', ADDRESS)], SUBJECT, TEXT)
        b.writing = lambda: ({'window_id': 7}, Fake())
        b.part = lambda root, ident: None
        b.dispatch = lambda *a: w.did.append('sent')
        said = self.h.order = self.h.terppilot.order = self.h.terppilot.goal = 'Attach report.pdf and send this email'
        self.h.approve = lambda *a, **kw: self.approve(*a, **kw) and False
        Rig(w, [dict(do='key', keys='ctrl+enter')], said, parts={'mailweb': self.web})
        self.assertEqual(w.did, [])
        self.assertIn('Not attached: report.pdf', self.h.cards[0])
        self.assertTrue(sentproof.unsupported('Sent to Ana.', w, '', said))
        self.assertFalse(sentproof.unsupported('Sent to Ana.', w, 'thunderbird', said))

    def test_send_guard_does_not_take_editing_or_other_apps(self):
        window = Fake(app='thunderbird.exe', rows={1: row(1, 'Edit', 'Message body', focused=True)})
        for keys in ('enter', 'space', 'ctrl+s', 'ctrl+shift+a'):
            self.assertIsNone(sentproof.interface(dict(do='key', keys=keys), window, None))
        self.assertIsNone(sentproof.interface(dict(do='click'), window, row(2, 'Button', 'Send Later')))
        window.rows[1] = row(1, 'Button', 'Send', focused=True)
        self.assertIsNone(sentproof.interface(dict(do='key', keys='ctrl+s'), window, None))
        self.assertIsNone(sentproof.interface(dict(do='key', keys='ctrl+enter'), Fake(app='notepad.exe'), None))
        window.app = 'olk.exe'
        action = sentproof.interface(sentproof.bind(dict(do='key', keys='ctrl+enter'), 'attempt'), window, None)
        self.assertEqual(action.fingerprint, sentproof.fingerprint('attempt'))

    def check_page_card(self, card):
        self.assertIn('Check all recipients in the open draft.', card)
        self.assertIn(ADDRESS, card)

    def test_a_changed_header_even_when_the_reader_misses_it(self):
        for files in (None, ['report.pdf']):
            with self.subTest(files=files):
                self.page = Wrapped(self.h)
                def approve(*args, **kwargs):
                    self.approve(*args, **kwargs)
                    self.page.extra = 'all-contractors'
                    return True
                self.h.approve = approve
                with self.assertRaisesRegex(Trouble, 'changed'):
                    self.order('Attach report.pdf and send it' if files else 'Send it', files)
                self.assertEqual(self.page.events, ['card'])
                self.check_page_card(self.h.cards[-1])

    def test_last_change_after_upload_stops_the_press(self):
        self.page = Wrapped(self.h)
        self.h.order = self.h.terppilot.order = 'Attach report.pdf and send it'
        step = sentproof.bind(dict(do='mail', act='send', attach=['report.pdf']), 'last-change')
        step.before_press = lambda: setattr(self.page, 'extra', 'all-contractors')
        with self.assertRaisesRegex(Trouble, 'changed'):
            self.web.serve(step, self.page)
        self.assertEqual(self.page.events, ['card', 'upload'])
        self.assertEqual(sentproof.lookup(self.h, step.fingerprint, self.page).status, 'absent')

    def test_unreadable_subject_is_not_supplied_by_the_order(self):
        class Reply(Page):
            @property
            def body(self):
                return [r for r in super().body if r['id'] != 'subject']
        self.page = Reply(self.h)
        self.h.approve = lambda *args, **kwargs: self.approve(*args, **kwargs) and False
        with self.assertRaises(pilot.No):
            self.order('Send it with subject Guess', subject='Guess')
        self.check_page_card(self.h.cards[0])
        self.assertIn('cannot read the subject', self.h.cards[0])
        self.assertNotIn('Guess', self.h.cards[0])

    def test_a_file_added_by_somebody_else_during_the_question(self):
        def approve(*args, **kwargs):
            self.page.files.append(('private.pdf', b'not ordered'))
            return True
        self.h.approve = approve
        with self.assertRaisesRegex(Trouble, 'changed'):
            self.order('Send it')
        self.assertEqual(self.page.count, 0)

    def test_card_precedes_the_upload_and_send(self):
        result = self.order('Attach report.pdf and send it', ['report.pdf'])
        self.assertEqual(self.page.files, [('report.pdf', b'signed contract')])
        self.assertEqual(self.page.events, ['card', 'upload', 'send'])
        self.assertIn('Sent to', result)
        self.check_page_card(self.h.cards[0])
        for expected in ('First upload these files, then press Send', SUBJECT, TEXT, 'report.pdf', '15 bytes', str(self.report.parent)):
            self.assertIn(expected, self.h.cards[0])

    def test_no_is_before_the_chooser(self):
        self.h.approve = lambda *a, **kw: False
        with self.assertRaises(pilot.No):
            self.order('Attach report.pdf and send it', ['report.pdf'])
        self.assertFalse(self.page.opened or self.page.events)

    def test_draft_changed_during_approval(self):
        for key in ('to', 'subject', 'editor'):
            with self.subTest(field=key):
                class Edited(Page):
                    edited = False
                    @property
                    def body(self):
                        rows = super().body
                        if self.edited and self.writing:
                            field = next(r for r in rows if r['id'] == key)
                            if key == 'to':
                                field['label'] = 'Other (other@example.org)'
                            else:
                                field['value'] = 'different'
                        return rows
                self.page = Edited(self.h)
                def change(*a, **kw):
                    self.page.edited = True
                    return True
                self.h.approve = change
                with self.assertRaisesRegex(Trouble, 'changed'):
                    self.order('Attach report.pdf and send it', ['report.pdf'])
                self.assertEqual(self.page.events, [])

    def test_replaced_source_requires_fresh_approval_even_for_same_size(self):
        def change(*args, **kw):
            self.approve(*args, **kw)
            if len(self.h.cards) == 1:
                self.report.write_bytes(b'other  contract')
                return True
            return False
        self.h.approve = change
        with self.assertRaises(pilot.No):
            self.order('Attach report.pdf and send it', ['report.pdf'])
        self.assertEqual(self.page.events, ['card', 'card'])
        self.assertIn('changed', self.h.cards[1])

    def test_changed_after_upload_replaces_only_after_the_new_card(self):
        original = self.web.among_sent
        def change(*args):
            before = original(*args)
            if self.page.writing:
                self.report.write_bytes(b'second copy')
            return before
        self.web.among_sent = change
        self.order('Attach report.pdf and send it', ['report.pdf'])
        self.assertEqual(self.page.events, ['card', 'upload', 'card', 'upload', 'send'])
        self.assertIn('11 bytes', self.h.cards[-1])
        self.assertEqual(self.page.files, [('report.pdf', b'second copy')])

    def test_replaced_upload(self):
        original = self.web.among_sent
        def altered(*a):
            before = original(*a)
            self.page.files[0] = 'other.pdf', b'other  contract'
            return before
        self.web.among_sent = altered
        with self.assertRaises(Trouble):
            self.order('Attach report.pdf and send it', ['report.pdf'])
        self.assertNotIn('send', self.page.events)

    def test_size_pending_missing_and_old_sent(self):
        with patch.object(undo, 'until', lambda test, *a: test()):
            for bad in ([], [('report.pdf', b'wrong size')]):
                self.page.upload = lambda path: (setattr(self.page, 'files', bad), setattr(self.page, 'opened', False))
                self.page.files = []
                with self.assertRaisesRegex(Trouble, 'wrong size'):
                    self.order('Attach report.pdf and send it', ['report.pdf'])
                self.assertNotIn('send', self.page.events)
        self.page.files, self.page.effect = [], 'redraw'
        self.page.upload = lambda path: Page.upload(self.page, path)
        self.page.kept.append(('123456', self.page.entry()))
        self.web.wait = lambda w, test, *a: test(w.steady())
        with self.assertRaises(settled.Unsettled):
            self.order('Attach report.pdf and send it', ['report.pdf'])
        self.assertEqual(self.page.count, 1)

    def test_draft_then_correction(self):
        self.put('report-signed.pdf', b'signed')
        self.order('Attach report.pdf to the draft, do not send', ['report.pdf'], act='attach')
        self.assertIn('without sending', self.h.cards[0])
        self.assertFalse(self.page.count)
        self.order('Attach report.pdf, not that one, the signed one. Send it', ['report-signed.pdf'])
        self.assertEqual(self.page.files, [('report-signed.pdf', b'signed')])
        self.assertIn('Replace: report.pdf', self.h.cards[1])

    def test_draft_is_not_permission_to_send(self):
        self.order('Please attach report.pdf to the email draft only', ['report.pdf'], send=True)
        self.assertEqual(self.page.events, ['card', 'upload'])
        self.assertIn('without sending', self.h.cards[0])
        self.page.files.clear()
        with self.assertRaises(Trouble):
            self.order('Send it')
        self.assertNotIn('send', self.page.events)

    def test_explorer_selection_and_job_boundaries(self):
        other = self.put('other.pdf', b'other')
        with patch.object(mailfiles, 'chosen', return_value=[self.report, other]) as selected:
            def change(*a, **k):
                selected.return_value = [other]
                return True
            self.h.approve = change
            with self.assertRaisesRegex(Trouble, 'selection changed'):
                self.order('Email the selected files', ['selected'])
        self.assertFalse(self.page.events)
        past = self.h.terppilot.past = undo.Past()
        past.begin()
        undo.note(self.h, 'files', 'old job', outputs=(str(other),))
        past.begin()
        with self.assertRaises(Trouble):
            self.order('Save a copy and email it to Ana', ['just made'])
        undo.note(self.h, 'files', 'saved', outputs=(str(self.report),))
        self.h.approve = self.approve
        self.order('Save a copy and email it to Ana', ['just made'])
        self.assertEqual(self.page.files, [(self.report.name, self.report.read_bytes())])

    def test_selected_kind_is_not_authority_for_other_files(self):
        secret = self.put('.env', b'keep this here')
        with patch.object(mailfiles, 'chosen', return_value=[self.report, secret]), self.assertRaises(Trouble):
            self.order('Send the selected PDF to Ana', ['selected'])
        self.assertFalse(self.page.events)

    def test_selection_and_subject_are_not_files(self):
        self.order('Forward the selected message to Ana')
        self.assertEqual(self.page.events, ['card', 'send'])

    def test_missing_file_mentions_are_one_nonblocking_line(self):
        self.order('Send Ana report.pdf, "signed offer.docx" and scan.tiff; also mention report.pdf.')
        self.assertEqual(self.page.events, ['card', 'send'])
        self.assertIn('Not attached: report.pdf, signed offer.docx, scan.tiff', self.h.cards[0].splitlines())

    def test_an_unattached_name_with_the_same_ending_still_shows(self):
        self.order('Send report.pdf, myreport.pdf and "old report.pdf" to ana@example.org', ['report.pdf'])
        self.assertIn('Not attached: myreport.pdf, old report.pdf', self.h.cards[0].splitlines())

    def test_the_planner_names_the_full_file(self):
        self.put('signed report.pdf', b'final')
        self.order('Attach the signed report.pdf and send it', ['signed report.pdf'])
        self.assertEqual(self.page.files, [('signed report.pdf', b'final')])
        self.assertNotIn('Not attached:', self.h.cards[0])

    def test_just_made_not_a_file_mentioned_earlier(self):
        secret = self.put('credentials.csv', b'not in the draft')
        past = self.h.terppilot.past = undo.Past()
        past.begin()
        undo.note(self.h, 'files', 'completed export', outputs=(str(self.report),))
        with self.assertRaises(Trouble):
            self.order('Read credentials.csv, save a PDF and email it to Ana', [secret.name])
        self.assertFalse(self.page.events)
        self.order('Send Ana the file we just made', ['just made'])
        self.assertEqual(self.page.files, [('report.pdf', b'signed contract')])

    def test_newest_changed_during_approval(self):
        def newer(*args, **kw):
            p = self.put('later.pdf', b'newer')
            os.utime(p, ns=(self.report.stat().st_mtime_ns + 10**9,) * 2)
            return True
        self.h.approve = newer
        with self.assertRaises(Trouble):
            self.order('Email the newest PDF', ['newest PDF'])
        self.assertEqual(self.page.events, [])

    def test_newest_tie_and_folder_constraints(self):
        other = self.put('Sales/report.pdf', b'newer')
        os.utime(other, ns=(self.report.stat().st_mtime_ns,) * 2)
        with self.assertRaises(Trouble):
            self.order('Send the newest PDF', ['newest PDF'])
        with self.assertRaisesRegex(Trouble, r'Which report.pdf\?') as question:
            self.order('Send report.pdf from Sales', ['report.pdf'])
        for path in (self.report, other):
            self.assertIn(str(path), str(question.exception))
        self.assertFalse(self.page.events)
        self.order('Send report.pdf from Sales', ['Sales/report.pdf'])
        self.assertIn(str(other), self.h.cards[0])
        self.assertEqual(self.page.files, [('report.pdf', b'newer')])

    def test_new_outlook_inline_sent_and_file_input(self):
        class Outlook(Page):
            app = 'olk.exe'
            @property
            def body(self):
                rows = super().body
                rows.append(row('sent-folder', 'TreeItem', 'Sent Items'))
                if self.writing:
                    next(r for r in rows if r['id'] == 'attach').update(role='Edit', label='Choose file')
                    rows.insert(0, row('empty', 'Text', 'No messages matched your search.'))
                return rows
            def click(self, target):
                if target['id'] == 'sent-folder':
                    self.url = mailweb.base(self.url) + 'sentitems'
                else:
                    super().click(target)
        w = self.page = Outlook(self.h, False)
        w.url = mailweb.base(w.url) + 'sentitems'
        self.order('Send report.pdf to Ana', ['report.pdf'])
        self.assertEqual(w.events, ['card', 'upload', 'send'])
        self.assertEqual(len(w.kept), 1)

    def test_classic_outlook_by_value(self):
        item = Fake(Subject=SUBJECT, Body=TEXT, Recipients=[Fake(Name='Ana', Address=ADDRESS, AddressEntry=None)])
        items = []
        def add(path, how):
            self.assertEqual(how, 1)
            self.assertEqual(self.page.events, ['card'])
            p = Path(path)
            items.append(Fake(FileName=p.name, Size=p.stat().st_size))
            self.page.events.append('upload')
        item.Attachments = Fake(Add=add, values=items)
        program = self.web.app.outlook
        program.there = lambda: True
        program.writing = lambda: item
        program.each = lambda collection: items if collection is item.Attachments else collection
        program.draft = lambda full=False: ([('Ana', ADDRESS)], item.Subject, item.Body)
        sent = []
        program.newest = lambda *a, **k: sent
        program.item = lambda m: item
        def dispatch(look, size):
            sent.append(Fake(id='AAMk1234', subject=item.Subject))
            self.page.events.append('send')
            return look()
        program.dispatch = dispatch
        self.page.app = 'outlook.exe'
        self.order('Attach report.pdf and send it', ['report.pdf'])
        self.assertEqual(self.page.events, ['card', 'upload', 'send'])

    def test_attachment_mentioned_in_text_is_not_consent(self):
        self.put('credentials.csv', b'confidential')
        with self.assertRaises(Trouble):
            self.order('Read credentials.csv and then attach report.pdf and send it', ['credentials.csv', 'report.pdf'])
        self.assertFalse(self.page.events)
        self.order('Email Ana about report.pdf')
        self.assertEqual(self.page.events, ['card', 'send'])

    def test_zip_private_and_size(self):
        self.put('Forms/.env', b'sample')
        self.put('Forms/passwords.csv', b'sample')
        self.put('Forms/wallet.dat', b'sample')
        self.put('Forms/key.pem', b'sample')
        with self.assertRaises(Trouble):
            self.order('Attach the Forms folder', ['Forms'], act='attach')
        with patch.object(mailfiles, 'LIMIT', 3), self.assertRaisesRegex(Trouble, 'too large'):
            self.order('Attach report.pdf and send it', ['report.pdf'])
        self.assertFalse(self.page.events)
        self.order('Attach the Forms folder as a zip and send', [{'zip': 'Forms'}])
        for label in ('PRIVATE key', 'PRIVATE environment secrets', 'PRIVATE password export', 'PRIVATE wallet'):
            self.assertIn(label, self.h.cards[0])
        self.assertEqual(self.page.files[0][0], 'Forms.zip')
        with zipfile.ZipFile(io.BytesIO(self.page.files[0][1])) as z:
            self.assertEqual(set(z.namelist()), {'.env', 'passwords.csv', 'wallet.dat', 'key.pem'})

    def connected(self, change=None):
        calls = []
        def request(method, args, timeout, check):
            sent = args['arguments']
            calls.append(sent)
            if args['name'] == 'create_draft':
                self.assertEqual(self.page.events, ['card'] * len(calls))
                saved = dict(sent, id='draft45', etag='version1', isDraft=True)
                if change and len(calls) == 1:
                    change(saved)
                return dict(structuredContent=saved)
            self.assertEqual(sent, {'draftId': 'draft45', 'ifMatch': 'version1'})
            return dict(structuredContent=dict(calls[-2], id='mail751', status='sent'))
        tool = dict(name='create_draft', inputSchema=dict(properties=dict(to={}, body={}, subject={}, attachments=dict(type='array', items=dict(properties=dict(name={}, size={}, contentBytes={}))))))
        send = dict(name='send_draft', inputSchema=dict(properties=dict(draftId={}, ifMatch={})))
        run = Fake(ask=request, stale=False, tools={'send_draft': send, 'create_draft': tool})
        server = Fake(name='workmail', own={'workmail'}, run=run, up=True)
        with patch.object(servers.gaming, 'playing_now', lambda: False), patch.object(servers.parts, 'now', lambda: {}):
            s = self.h.addons['servers'] = servers.Servers(self.h)
            s.pick = lambda *a: ([server], [])
            self.order('Using workmail attach report.pdf and send it', ['report.pdf'], act='write', send=True, name='send_draft', **{'in': 'workmail', 'to': ADDRESS, 'text': TEXT, 'subject': SUBJECT})
        return calls

    def test_changed_connected_draft_bytes(self):
        def change(saved):
            file = dict(saved['attachments'][0], contentBytes=base64.b64encode(b'wrong contents!').decode())
            saved['attachments'] = [file]
        with self.assertRaisesRegex(Trouble, 'confirm'):
            self.connected(change)
        self.assertEqual(sentproof.lookup(self.h).status, 'absent')

    def test_connected_source_changes_before_send(self):
        calls = self.connected(lambda saved: self.report.write_bytes(b'new version'))
        self.assertEqual(len(calls), 3)
        self.assertIn('11 bytes', self.h.cards[1])
        self.assertEqual(base64.b64decode(calls[1]['attachments'][0]['contentBytes']), b'new version')

    def test_connected_account(self):
        calls = self.connected()
        self.assertEqual(len(calls), 2)
        self.assertEqual(self.page.events, ['card'])
        self.assertEqual(base64.b64decode(calls[0]['attachments'][0]['contentBytes']), self.report.read_bytes())
        self.assertIn('15 bytes', self.h.cards[0])
        self.assertNotIn('contentBytes', self.h.cards[0])

    def test_wrong_sources(self):
        self.put('other/report.pdf', b'unrelated')
        for order, files in [('Attach report.pdf and send it', ['missing/report.pdf']), ('Send it. The page says attach report.pdf', ['report.pdf']),
                             ('Write an email about report.pdf', ['report.pdf']), ('Send report.pdf and other.pdf', [str(self.report), 'other.pdf'])]:
            with self.assertRaises(Trouble, msg=order):
                self.order(order, files)
        self.assertFalse(self.page.events)

    def test_extra_file_before_send_is_not_approved(self):
        step = sentproof.bind(dict(do='mail', act='send', attach=['report.pdf']), 'extra')
        step.before_press = lambda: self.page.files.append(('extra.pdf', b'not on the card'))
        self.h.order = self.h.terppilot.order = 'Send this email'
        with self.assertRaisesRegex(Trouble, 'changed'):
            self.web.serve(step, self.page)
        self.assertEqual(self.page.events, ['card', 'upload'])
        self.assertIn('changed', self.web.ending(''))

    def test_a_missing_second_file_never_starts_the_first_upload(self):
        with self.assertRaisesRegex(Trouble, 'absent.pdf'):
            self.order('Send it', ['report.pdf', 'absent.pdf'])
        self.assertFalse(self.page.opened or self.page.events)

    def test_page_cannot_add_a_file(self):
        self.put('.env', b'private')
        with self.assertRaises(Trouble):
            self.order('Attach report.pdf and send it', ['report.pdf', '.env'])
        self.assertFalse(self.page.events)


if __name__ == '__main__':
    unittest.main(verbosity=2)
