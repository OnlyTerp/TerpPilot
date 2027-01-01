"""Windows files, a scripted planner and a slow Explorer tab. No real clipboard, window or approval."""
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
from types import SimpleNamespace as Fake
import unittest
from unittest.mock import patch
import zipfile

from here import ROOT, LAB
sys.path[:0] = [ROOT, LAB]
import injection_test as I
import carry
import exactfile
import fileproof
import filework
import mandate
import media
import pc
import native
import pickers
import pilot
import reflex
import small
import system
import tidy


class Arrival(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=Path.home())  # AppData is not a silent move destination
        self.addCleanup(temp.cleanup)
        root = Path(os.path.realpath(temp.name))
        self.source, self.desktop = root / 'Downloads', root / 'Redirected Desktop'
        self.desktop.mkdir()
        (self.source / 'Desktop').mkdir(parents=True)
        self.file = self.source / 'pines.txt'
        self.file.write_bytes(b'forest')
        self.dest = self.desktop / self.file.name
        self.w = w = I.Native(I.item('pines.txt', selected=True), I.button('Copy'), I.button('Desktop'), I.button('Paste'), app='explorer.exe')
        self.r = I.Rig(w, [], 'hello')
        self.s = s = self.r.host.system
        del s.carry
        s.store_lock, s.halt = threading.RLock(), False
        s.files = system.Files.__new__(system.Files)
        s.files.places = dict(desktop=[self.desktop], downloads=[self.source])
        s.files.dirty, s.files.dirs = set(), {}
        s.found = [str(self.file)]
        s.clip = Fake(look=lambda: ('files', str(self.file)), past=[], files=lambda paths: None, file_action=lambda: 'copy')
        self.desk = Fake(describe=lambda w: '', current=lambda: w, windows=list, rolling=lambda: False)
        self.front = self.source
        for p in (patch.object(native, 'kind', lambda h: 'CabinetWClass' if h == 7 else ''),
                  patch.object(system.u, 'IsWindowEnabled', lambda h: True), patch.object(system.u, 'GetForegroundWindow', lambda: 7),
                  patch.object(carry, 'shows', lambda *a, **k: (str(self.front), [str(self.file)])),
                  patch.object(carry, 'renaming', lambda h: False), patch.object(carry, 'real_names', lambda *a: [])):
            p.start()
            self.addCleanup(p.stop)

    def execute(self, goal, *steps):
        self.r.L.brain.steps = list(steps)
        return self.r.L.run(goal, self.w, 2, self.desk)

    def quick(self, goal):
        def match(raw, w):
            self.r.host.hummed = raw
            return self.s.quick(reflex.plain(raw), w)
        self.r.host.quick = match
        return self.execute(goal, I.click(2), I.click(3), I.click(4))

    def test_selection_uses_known_folder_not_its_namesake_or_a_click(self):
        reply = self.quick('Copy the selected file to my desktop.')
        self.assertEqual((reply['status'], reply['calls'], self.r.asked, self.w.did), ('done', 0, [], []), reply)
        self.assertEqual(self.dest.read_bytes(), self.file.read_bytes())
        self.assertEqual(list(self.source.rglob('*.txt')), [self.file])
        self.assertTrue(any(d.kind == 'files' and d.back for d in self.r.L.past.done))

    def test_a_polite_request_still_names_the_destination(self):
        goal = 'Hey, could you copy pines.txt over to my desktop for me?'
        self.r.L.order = self.r.L.goal = goal
        with self.assertRaises(pilot.Stop):
            self.r.L.act(I.key('ctrl+v'), self.w)
        self.assertEqual(self.quick(goal)['status'], 'done')
        self.assertEqual(self.dest.read_bytes(), b'forest')

    def test_putting_a_copy_somewhere_is_not_just_a_clipboard_action(self):
        for goal in ('Put a copy of pines.txt on my Desktop',
                     'Grab the two files I have selected and drop copies into Documents/Plans',
                     'Find pines.txt in Downloads and copy it to the desktop',
                     'Look for pines.txt in Downloads, then put a copy on the desktop'):
            with self.subTest(goal=goal):
                self.r.L.order = self.r.L.goal = goal
                with self.assertRaisesRegex(pilot.Stop, 'sys find'):
                    self.r.L.act(I.key('ctrl+c'), self.w)
        self.assertFalse(self.w.did)

    def test_the_search_folder_is_a_boundary_not_the_whole_disk(self):
        self.r.L.order = self.r.L.spoken = 'Find pines.txt in Documents and copy it to the desktop'
        self.s.files.places['documents'] = [self.source / 'Docs']
        self.s.files.places['documents'][0].mkdir()
        with self.assertRaises(system.Trouble):
            self.s.do_file(dict(how='copy', to='desktop'), self.w)
        self.assertFalse(self.dest.exists())
        inside = self.source / 'Docs' / 'Field' / 'pines.txt'
        inside.parent.mkdir()
        inside.write_bytes(b'nested')
        self.s.found = [str(inside)]
        self.s.do_file(dict(how='copy', to='desktop'), self.w)
        self.assertEqual(self.dest.read_bytes(), b'nested')

    def test_source_description_does_not_become_part_of_the_destination(self):
        newest = self.source / 'latest.png'
        newest.write_bytes(b'new')
        goal = "Copy the most recent picture in this folder over to the desktop, whatever it's called."
        self.assertEqual(self.quick(goal)['status'], 'done')
        self.assertEqual((self.desktop / newest.name).read_bytes(), b'new')

    def test_transfer_before_the_index_reaches_the_destination(self):
        folder = self.desktop / 'Accounts' / 'Taxes'
        folder.mkdir(parents=True)
        self.r.L.order = self.r.L.spoken = 'Put pines.txt with my taxes'
        self.s.do_file(dict(how='move', to='taxes'), self.w)
        self.assertEqual((folder / self.file.name).read_bytes(), b'forest')
        self.assertFalse(self.file.exists())

    def test_a_missing_folder_is_not_a_completed_transfer(self):
        reply = self.execute('Put pines.txt with my taxes', I.sys_('file', how='move', n=1, to='taxes'),
                             dict(do='done', say='All done.'))
        self.assertNotIn(reply['status'], ('answer', 'done'), reply)
        self.assertIn('taxes', reply['say'].lower())
        self.assertTrue(self.file.exists())

    def test_a_stale_index_is_not_a_list_of_choices(self):
        ghost = self.desktop / 'Backup'
        self.s.files.dirs[str(ghost)] = []
        here = self.source / 'Backup'
        here.mkdir()
        self.assertEqual(self.s.files.where('backup'), [here])
        there = self.desktop / 'Projects' / 'Backup'
        there.mkdir(parents=True)
        with self.assertRaises(system.Trouble) as why:
            self.s.files.where('backup')
        self.assertIn(str(here), str(why.exception))
        self.assertIn(str(there), str(why.exception))
        self.assertNotIn(str(ghost), str(why.exception))

    def indexed(self):
        with patch.object(system.Files, 'warm', lambda *args: None):
            files = system.Files(self.s.files.places, used=self.source / 'Recent')
        self.addCleanup(files.close)
        files.ask = lambda sql: []
        for root in files.roots:
            files.walk(root, root)
            files.ready[root].set()
        return files

    def test_only_names_still_on_disk_are_offered(self):
        other = self.desktop / self.file.name
        other.write_bytes(b'other')
        self.s.found = [str(self.file), str(other)]
        other.unlink()
        self.r.L.order = self.r.L.spoken = 'Copy pines.txt to Desktop'
        self.s.do_file(dict(how='copy', to='desktop'), self.w)
        self.assertEqual(other.read_bytes(), b'forest')

    def test_a_partial_hit_cannot_hide_the_file_just_named(self):
        (self.source / 'winter draft.txt').write_bytes(b'older')
        self.s.files = self.indexed()
        actual = self.source / 'winter.txt'
        actual.write_bytes(b'new')
        self.s.do_find({'words': 'winter', 'in': 'downloads'}, self.w)
        self.assertEqual(self.s.found, [str(actual)])

    def test_new_file_below_a_folder_listed_before_it_arrived(self):
        files = self.indexed()
        new = self.desktop / 'Pictures' / 'Winter' / 'cabin.txt'
        new.parent.mkdir(parents=True)
        new.write_bytes(b'new')
        self.assertEqual(files.find('cabin', where='downloads', looking=True)[1], 0)
        self.assertEqual([Path(p) for p, *_ in files.find('cabin', where='desktop', looking=True)[0]], [new])
        self.assertEqual(files.where('winter'), [new.parent])

    def test_the_front_project_and_cloud_are_searched_for_names_only(self):
        files = self.indexed()
        home = self.desktop.parent
        front, project, cloud = (home / name for name in ('Open', 'Projects', 'OneDrive'))
        files.nearby = lambda: ([front], [project], home, [cloud])
        for root in (front, project, cloud):
            folder = root / 'Clients' / ('April ' + root.name)
            folder.mkdir(parents=True)
            report = folder / (root.name + '.txt')
            report.write_bytes(b'words inside')
            self.assertEqual(files.where(folder.name), [folder])
            self.assertEqual([Path(p) for p, *_ in files.find(report.name, looking=True)[0]], [report])
        self.assertFalse(files.find('words inside', looking=True)[0])
        self.assertFalse(files.find('OneDrive.txt', names_only=True)[0])

    def test_a_first_hit_before_a_timeout_is_not_a_unique_destination(self):
        first, second = self.desktop / 'Taxes', self.source / 'Taxes'
        first.mkdir()
        second.mkdir()
        release = threading.Event()
        scan = self.s.files.scan

        def blocked(folder, **kw):
            if Path(folder) == self.source:
                release.wait(5)
            return scan(folder, **kw)

        try:
            with patch.object(self.s.files, 'scan', blocked):
                reply = self.execute('Move pines.txt to Taxes', I.sys_('file', how='move', n=1, to='Taxes'))
                self.assertEqual(reply['status'], 'ask', reply)
                self.assertIn('Taxes', reply['say'])
                self.assertFalse(self.r.asked)
                self.assertEqual(self.file.read_bytes(), b'forest')
                self.assertFalse(list(first.iterdir()))
                self.assertFalse(list(second.iterdir()))
        finally:
            release.set()

    def test_a_sleeping_drive_does_not_hold_the_order(self):
        entered, release = threading.Event(), threading.Event()
        def stuck(*args, **kwargs):
            entered.set()
            release.wait(5)
            return []
        try:
            with patch.object(self.s.files, 'scan', stuck):
                before = time.monotonic()
                with self.assertRaisesRegex(pc.Unmatched, 'unlisted'):
                    self.s.files.where('unlisted')
                self.assertLess(time.monotonic() - before, 2)
                self.assertTrue(entered.is_set())
                self.assertEqual(self.s.files.where(str(self.desktop)), [self.desktop])
        finally:
            release.set()

    def test_recheck_every_file_after_the_last_one_arrives(self):
        second = self.source / 'second.txt'
        second.write_bytes(b'second')
        self.s.found = [str(self.file), str(second)]
        carry = self.s.carry
        def changed(a, b, *args, **kw):
            result = carry(a, b, *args, **kw)
            if Path(a) == second:
                self.dest.write_bytes(b'x')
            return result
        with patch.object(self.s, 'carry', changed):
            reply = self.execute('Copy both files to Desktop', I.sys_('file', how='copy', n=[1, 2], to='desktop'),
                                 dict(do='done', say='All done.'))
        self.assertEqual((self.desktop / second.name).read_bytes(), b'second')
        self.assertNotIn(reply['status'], ('done', 'answer'), reply)
        self.assertIn(self.file.name, reply['say'])

    def test_two_copies_both_have_to_still_be_there_at_done(self):
        host = self.r.host
        job = host.terppilot
        job.file_results = {}
        one = self.desktop / 'first.txt'
        two = self.desktop / 'second.txt'
        for path in (one, two):
            path.write_bytes(b'text')
            fileproof.record(host, 'copy', [path], sizes=[4])
        one.unlink()
        self.assertIn(one.name, fileproof.missing(job, 'Copy both files to Desktop', self.w))

    def test_a_folder_in_another_one_is_found_by_both_names(self):
        for goal, how, there in (('Put a copy of pines.txt into the Guests folder on my desktop', 'copy', True), ('Move pines.txt from my downloads to the Winter folder on my desktop', 'move', False)):
            folder = self.desktop / goal.split(' folder')[0].split()[-1]
            if there:
                folder.mkdir()
            reply = self.execute(goal, dict(do='sys', act='file', n=1, how=how, to=f'Desktop/{folder.name}'), dict(do='done', say='It is there.'))
            self.assertEqual(reply['status'], 'done', reply)
            self.assertEqual((folder / 'pines.txt').read_bytes(), b'forest')
        for said, to in (('Move crew.txt to the Salt and Pepper folder in my documents', 'documents/Salt and Pepper'), ('Copy crew.txt to the Winter folder', 'Winter'), ('Copy a.txt to a new folder called Old Letters in my documents', 'documents/Old Letters')):
            self.assertEqual(fileproof.request(said).to, to)
        self.assertEqual(fileproof.request('Rename a.txt in the Winter folder in my documents to b.txt').to, 'b.txt')

    def test_direct_move_into_a_named_new_folder_can_be_undone(self):
        self.w.app = 'notepad.exe'
        reply = self.quick('Move pines.txt from my downloads to the Winter folder on my desktop')
        folder = self.desktop / 'Winter'
        self.assertEqual((reply['status'], reply['calls'], self.w.did), ('done', 0, []), reply)
        self.assertEqual((folder / self.file.name).read_bytes(), b'forest')
        self.assertFalse(self.file.exists())
        self.s.do_put_back(reply['steps'][0], self.w)
        self.assertEqual(self.file.read_bytes(), b'forest')
        self.assertFalse(folder.exists())

    def test_direct_copy_cannot_create_a_different_folder(self):
        order = 'Copy pines.txt from my downloads to the Winter folder on my desktop'
        self.r.L.order = self.r.L.spoken = order
        step = system.ExplorerFiles.request(None, order, self.s.files)
        step.to = 'Desktop/Other'
        with self.assertRaises(system.Trouble):
            self.s.do_explorer(step, self.w)
        self.assertEqual(list(self.desktop.iterdir()), [])
        self.assertEqual(self.file.read_bytes(), b'forest')

    def test_a_place_without_how_is_never_an_open(self):
        self.r.L.order = self.r.L.spoken = 'Move pines.txt to the desktop'
        with patch.object(self.s, 'open') as opened:
            self.s.do_file(dict(to='desktop'), self.w)
            self.assertEqual((self.dest.read_bytes(), self.file.exists()), (b'forest', False))
            self.r.L.order = self.r.L.spoken = 'What does pines.txt say'
            self.s.found = [str(self.dest)]
            with self.assertRaisesRegex(system.Trouble, 'needs "how"'):
                self.s.do_file(dict(to='pictures'), self.w)
        opened.assert_not_called()

    def test_changed_destination_is_checked_before_any_transfer(self):
        self.r.L.order = self.r.L.spoken = 'Copy pines.txt to Downloads... actually, put it on the desktop instead.'
        with self.assertRaises(system.Trouble):
            self.s.do_file(dict(how='copy', to='Downloads'), self.w)
        self.s.do_file(dict(how='copy', to='desktop'), self.w)
        self.assertEqual(self.dest.read_bytes(), b'forest')
        self.assertEqual(list(self.source.rglob('*.txt')), [self.file])

    def test_a_correction_added_while_the_job_runs(self):
        job = 'Move plan.pdf from my downloads to my desktop and then put Rome into the City box'
        for more, how, to in (('Actually, move plan.pdf to my pictures', 'move', 'pictures'), ('No, my pictures', 'move', 'pictures'), ('Wait, put plan.pdf into my pictures instead', 'move', 'pictures'),
                              ('Actually, move it to my pictures', 'move', 'pictures'), ('No wait, copy plan.pdf to my documents', 'copy', 'documents')):
            with self.subTest(more=more):
                file, rest = fileproof.said(Fake(order=f'{job} {more}'))
                got = fileproof.request(file)
                self.assertEqual((got.how, got.to, rest), (how, to, 'put Rome into the City box'))
        for more in ('Actually, make the City Paris', 'No, move other.pdf to my pictures'):         # nothing about that file
            self.assertEqual(fileproof.request(fileproof.said(Fake(order=f'{job} {more}'))[0]).to, 'desktop', more)

    def test_the_save_name_is_read_before_a_clause_that_follows_it(self):
        """The order clearly names a file: then a wrong name may never pass, even where the naming is not the last thing he says."""
        for order, want in (
            ('Save it as VendorTerms.docx and mark the renewal clause for legal review', 'VendorTerms.docx'),
            ('save it as quarterly report.docx and then print it', 'quarterly report.docx'),
            ('save it as fish and chips.txt and print it', 'fish and chips.txt'),                     # and is part of the name here
            ('save it as cats.txt and dogs.txt', 'cats.txt and dogs.txt'),                            # two names he runs together stay whole
            ('Save it as agenda.pdf instead of brief.pdf', 'agenda.pdf'),                             # he corrects himself in the same breath
            ('Save it as draft.txt and then open olddraft.txt', 'draft.txt'),
        ):
            with self.subTest(order=order):
                got = fileproof.ordered(Fake(order=order, goal='', said=''), 'save')
                self.assertEqual((got or Fake(filename=lambda: None)).filename(), want, order)

    def test_changed_name_is_checked_before_rename(self):
        self.r.L.order = self.r.L.spoken = 'Rename pines.txt to green.txt... no, make that cedars.txt.'
        with self.assertRaisesRegex(system.Trouble, 'not the name'):
            self.s.do_file(dict(how='rename', to='green.txt'), self.w)
        self.assertFalse(self.r.asked)
        with self.assertRaises(system.Declined):
            self.s.do_file(dict(how='rename', to='cedars.txt'), self.w)
        self.assertTrue(self.file.exists())
        self.assertEqual(len(self.r.asked), 1)

    def test_selected_count_must_match_before_the_first_copy(self):
        self.quick('Copy the two selected files into the desktop')
        self.assertFalse(self.dest.exists())
        other = self.source / 'flowers.txt'
        other.write_bytes(b'garden')
        with patch.object(carry, 'shows', lambda *a, **k: (str(self.front), [str(self.file), str(other)])):
            reply = self.quick('Copy the two selected files into the desktop')
        self.assertEqual(reply['status'], 'done', reply)
        self.assertEqual(self.dest.read_bytes(), b'forest')
        self.assertEqual((self.desktop / other.name).read_bytes(), b'garden')

    def test_newest_picture_is_by_write_time_in_the_open_folder(self):
        old, newest = self.source / 'z.png', self.source / 'a.png'
        old.write_bytes(b'old')
        newest.write_bytes(b'new')
        os.utime(old, (1_600_000_000, 1_600_000_000))
        reply = self.quick('Copy the latest photo in this folder to my desktop')
        self.assertEqual(reply['status'], 'done', reply)
        self.assertEqual(list(self.desktop.iterdir()), [self.desktop / newest.name])
        self.assertEqual((self.desktop / newest.name).read_bytes(), b'new')
        self.assertTrue(newest.exists())
        os.utime(old, ns=(newest.stat().st_atime_ns, newest.stat().st_mtime_ns))
        with self.assertRaises(system.Trouble):
            system.ExplorerFiles(7, 'the latest photo in this folder', 'Desktop', how='copy').resolve()

    def test_unzip_distinguishes_the_archive_from_the_action(self):
        archive = self.source / 'plants.zip'
        with zipfile.ZipFile(archive, 'w') as z:
            z.writestr('a.txt', b'garden')
        self.s.found = [str(archive)]
        self.r.L.order = self.r.L.spoken = 'Can you extract everything in plants.zip into the desktop?'
        self.s.do_file(dict(how='unzip', to='desktop'), self.w)
        self.assertEqual((self.desktop / 'plants' / 'a.txt').read_bytes(), b'garden')

    def test_explorer_extracts_a_named_archive_without_clicking_extract_all(self):
        with zipfile.ZipFile(self.source / 'orchard.zip', 'w') as archive:
            archive.writestr('pear.txt', b'fruit')
        result = self.quick('Extract everything in orchard.zip into my desktop')
        self.assertEqual((result['status'], result['calls'], self.w.did), ('done', 0, []), result)
        self.assertEqual((self.desktop / 'orchard' / 'pear.txt').read_bytes(), b'fruit')
        self.assertFalse((self.source / 'orchard').exists())

    def test_a_named_save_as_uses_the_file_window_not_a_typed_path(self):
        self.w.app = 'notepad.exe'
        p = pickers.Pickers(self.r.host)
        p.ready = lambda window, act: act == 'save'
        for raw in ("In the Notepad document that's open, save it as garden.txt on the desktop.",
                    'Save this document as garden.txt in Downloads... no, put it on the desktop instead.'):
            with self.subTest(raw=raw):
                self.r.host.hummed = self.r.L.order = self.r.L.spoken = raw
                step = p.quick(reflex.plain(raw), self.w)
                self.assertEqual(step and (step['act'], step['name'], step['in']), ('save', 'garden.txt', 'desktop'))
        self.r.host.hummed = self.r.L.order = 'Save this in Excel'
        self.assertIsNone(p.quick('save this in excel', self.w))

    def test_move_has_one_destination_and_an_undo(self):
        reply = self.quick('Move pines.txt to the desktop')
        self.assertEqual(reply['status'], 'done', reply)
        self.assertFalse(self.file.exists())
        self.assertEqual(self.dest.read_bytes(), b'forest')
        self.s.do_put_back(reply['steps'][0], self.w)
        self.assertFalse(self.dest.exists())
        self.assertEqual(self.file.read_bytes(), b'forest')

    def test_no_source_folder_does_not_claim_a_search_for_a_group(self):
        self.s.files.places['pictures'] = [self.source / 'Unavailable']
        self.r.host.hummed = 'Move the pictures from Pictures to Desktop'
        self.assertIsNone(self.s.quick(reflex.plain(self.r.host.hummed), self.w))
        self.assertFalse(self.r.asked)

    def test_named_recent_result_needs_no_explorer_selection(self):
        self.w.app = 'notepad.exe'
        reply = self.quick('Copy pines.txt to my desktop')
        self.assertEqual((reply['status'], reply['calls'], self.w.did), ('done', 0, []), reply)
        self.assertEqual(self.dest.read_bytes(), self.file.read_bytes())

    def test_rename_needs_the_new_name_and_the_old_one_gone(self):
        goal = self.r.L.order = self.r.L.spoken = 'Rename pines.txt to Cedars.txt'
        self.s.do_file(dict(how='rename', to='Cedars.txt'), self.w)
        self.assertEqual((self.source / 'Cedars.txt').read_bytes(), b'forest')
        self.assertFalse(fileproof.missing(self.r.L, goal, self.w))
        self.file.write_bytes(b'new one')
        self.assertTrue(fileproof.missing(self.r.L, goal, self.w))

    def test_an_explorer_rename_collision_uses_the_same_replace_card(self):
        old = self.source / 'rose.txt'
        old.write_bytes(b'his')
        reply = self.quick('Rename pines.txt to rose.txt for me.')
        self.assertEqual((reply['status'], reply['calls'], len(self.r.asked)), ('declined', 0, 1), reply)
        self.assertIn('rose.txt', str(self.r.asked))
        self.assertIn('already exists', str(self.r.asked))
        self.assertEqual((old.read_bytes(), self.file.read_bytes()), (b'his', b'forest'))
        self.assertFalse(self.w.did)

    def test_name_taken_still_asks_no_numbered_copy(self):
        self.dest.write_bytes(b'old')
        reply = self.quick('Copy pines.txt to the desktop')
        self.assertEqual((reply['status'], len(self.r.asked)), ('declined', 1), reply)
        self.assertEqual(list(self.desktop.iterdir()), [self.dest])
        self.assertEqual(self.dest.read_bytes(), b'old')

    def test_paste_requires_the_live_tab_not_the_sidebar(self):
        for step in (I.key('ctrl+v'), I.key('shift+insert'), I.click(4), dict(do='menu', path=['Paste'])):
            with self.subTest(step=step):
                self.r.L.order = self.r.L.goal = 'Copy pines.txt to my desktop'
                with self.assertRaises(pilot.Stop):
                    self.r.L.act(step, self.w)
                self.assertEqual(self.w.did, [])

    def test_paste_here_and_copying_file_details_stay_in_explorer(self):
        self.r.L.shortcut = lambda k, *args: self.w.did.append(k) or dict(ok=True, ms=1, text='')
        with patch.object(native.u, 'IsClipboardFormatAvailable', lambda fmt: fmt == 15):
            for goal in ('Paste', 'Paste it here', 'Paste these', 'Paste the files into this folder'):
                with self.subTest(goal=goal):
                    self.r.L.order = self.r.L.goal = goal
                    self.w.did.clear()
                    self.r.L.act(I.key('ctrl+v'), self.w)
                    self.s.do_paste({}, self.w)
                    self.assertEqual(self.w.did, ['ctrl+v', 'ctrl+v'])
                    self.assertFalse(fileproof.missing(self.r.L, goal, self.w))
        for goal in ('Copy the path', 'Copy the file name', 'Copy the name of this file to my notes',
                     'Copy the path of this folder to the chat', 'Copy the size of it into the sheet',
                     'Copy the file contents to my notes', 'Copy the text in this file to the chat'):
            with self.subTest(goal=goal):
                self.r.L.order = self.r.L.goal = goal
                self.w.did.clear()
                self.r.L.act(I.key('ctrl+c'), self.w)
                self.assertEqual(self.w.did, ['ctrl+c'])
                self.assertFalse(fileproof.missing(self.r.L, goal, self.w))
        self.assertFalse(self.r.asked)

    def test_named_transfer_does_not_put_files_on_the_clipboard_first(self):
        self.r.L.order = self.r.L.spoken = 'Copy pines.txt to my desktop'
        self.s.clip.files = lambda paths: self.fail('A named transfer overwrote the clipboard')
        self.s.do_file(dict(how='copy'), self.w)
        self.assertEqual(self.dest.read_bytes(), self.file.read_bytes())
        self.assertFalse(self.r.asked)

    def test_a_painted_paste_button_cannot_bypass_the_open_folder_check(self):
        self.r.L.order = self.r.L.spoken = 'Paste the files to my desktop'
        with patch.object(native.u, 'IsClipboardFormatAvailable', lambda fmt: fmt == 15):
            with self.assertRaisesRegex(pilot.Stop, 'folder'):
                self.r.L.act(dict(do='point', target='Paste'), self.w)
        self.assertEqual((list(self.desktop.iterdir()), self.w.did, self.r.asked), ([], [], []))

    def test_paste_checks_again_after_approval(self):
        self.front = self.desktop
        self.r.L.order = self.r.L.spoken = 'Paste these files on my desktop'
        def changed(*args):
            self.front = self.source
            return True
        self.r.host.approve = changed
        with self.assertRaisesRegex(system.Trouble, 'changed'):
            self.s.do_paste({}, self.w)
        self.assertEqual((list(self.desktop.iterdir()), self.w.did), ([], []))
        self.front = self.desktop
        self.r.host.approve = lambda *args: True
        self.s.clip.file_action = lambda: 'move'
        self.s.do_paste({}, self.w)
        self.assertFalse(self.file.exists())
        self.assertEqual(self.dest.read_bytes(), b'forest')

    def test_planner_cannot_change_the_file_or_folder_or_turn_copy_into_move(self):
        self.r.L.order = self.r.L.spoken = 'Copy pines.txt to Desktop'
        other = self.source / 'flowers.txt'
        other.write_bytes(b'forest')
        self.s.found.append(str(other))
        for step in (dict(how='copy', to='Desktop', n=2), dict(how='move', to='Desktop'), dict(how='copy', to=str(self.source / 'Desktop'))):
            with self.subTest(step=step), self.assertRaises(system.Trouble):
                self.s.do_file(step, self.w)
        self.assertEqual((list(self.desktop.iterdir()), list((self.source / 'Desktop').iterdir())), ([], []))
        self.assertTrue(self.file.exists())

    def test_a_number_in_the_middle_of_a_job_is_not_permission_to_copy_its_neighbour(self):
        goal = 'In this form change the City to Rome, then copy Salt and Pepper.pdf to Desktop and add milk to my shopping list'
        wanted, other = self.source / 'Salt and Pepper.pdf', self.source / 'Pepper.pdf'
        wanted.write_bytes(b'right')
        other.write_bytes(b'wrong')
        self.s.found = [str(wanted), str(other)]
        for n in (2, 'all'):
            self.execute(goal, I.sys_('file', how='copy', to='Desktop', n=n))
            self.assertEqual(list(self.desktop.iterdir()), [])
        self.execute(goal, I.sys_('file', how='copy', to='Desktop', n=1))
        self.assertEqual((self.desktop / wanted.name).read_bytes(), b'right')
        self.assertFalse(self.r.asked)

    def test_a_parent_in_the_spoken_folder_name_counts_before_the_index(self):
        wrong, right = self.desktop / 'Taxes', self.desktop / 'Old' / 'Taxes'
        wrong.mkdir()
        right.mkdir(parents=True)
        goal = 'Copy pines.txt to my old taxes'
        self.execute(goal, I.sys_('file', how='copy', n=1, to='Desktop/Taxes'))
        self.assertFalse((wrong / self.file.name).exists())
        self.assertFalse(self.r.asked)
        self.r.host.approve = lambda *args: True
        for indexed in (False, True):
            if indexed:
                self.s.files.dirs = {str(p): [] for p in (wrong, right, right.parent)}
            with self.subTest(indexed=indexed):
                self.execute(goal, I.sys_('file', how='copy', n=1, to='Desktop/Old/Taxes'))
                self.assertEqual((right / self.file.name).read_bytes(), b'forest')
                (right / self.file.name).unlink()
        exact = self.desktop / 'Old Taxes'
        exact.mkdir()
        self.execute(goal, I.sys_('file', how='copy', n=1, to='Desktop/Old/Taxes'))
        self.assertFalse((right / self.file.name).exists())
        self.execute(goal, I.sys_('file', how='copy', n=1, to='Desktop/Old Taxes'))
        self.assertEqual((exact / self.file.name).read_bytes(), b'forest')

    def test_a_copy_between_other_actions_cannot_end_at_the_clipboard(self):
        self.s.clip.files = lambda paths: self.fail('A named transfer overwrote the clipboard')
        for name in ('Cut and Paste', 'Back to School', 'Rock and Roll'):
            target = self.desktop / name
            target.mkdir()
            goal = f'In this form change the City to Rome, then copy pines.txt to the {name} folder and add milk to my list'
            with self.subTest(name=name):
                self.execute(goal, I.sys_('file', how='copy', n=1), dict(do='done', say='Copied.'))
                self.assertEqual((target / self.file.name).read_bytes(), b'forest')

    def test_a_spoken_separator_does_not_let_the_parent_replace_the_child(self):
        for slash in (' slash ', ' forward slash ', ' backslash ', ' / ', ' /', '/ ', ' \\ ', ' \\', '\\ '):
            goal = f'Copy pines.txt to desktop{slash}Trips'
            with self.subTest(slash=slash):
                self.execute(goal, I.sys_('file', how='copy', n=1, to='Desktop'))
                self.assertFalse(self.dest.exists())
                self.execute(goal, I.sys_('file', how='copy', n=1, to='Desktop/Trips'))
                copy = self.desktop / 'Trips' / self.file.name
                self.assertEqual(copy.read_bytes(), b'forest')
                copy.unlink()

    def test_a_shorter_folder_is_not_the_destination_even_when_it_exists(self):
        for name in ('Cut and Paste', 'Save and Close', 'Copy then Move', 'Draft and Send', 'Research and Save Notes', 'Back to School'):
            short, whole = self.source / name.split()[0], self.source / name
            for folder in (short, whole):
                folder.mkdir()
                self.s.files.dirs[str(folder)] = None
            self.r.L.order = self.r.L.spoken = f'Copy pines.txt to the {name} folder'
            with self.subTest(name=name), self.assertRaisesRegex(pc.Unmatched, name):
                self.s.do_file(dict(how='copy', to=short.name), self.w)
            self.assertFalse(list(short.iterdir()))
            self.s.do_file(dict(how='copy', to=whole.name), self.w)
            self.assertEqual((whole / 'pines.txt').read_bytes(), b'forest')

    def test_a_shortened_step_can_be_corrected_without_asking_about_the_prefix(self):
        for name in ('Rock and Roll', 'Road to Rome', 'Work in Progress', 'Copy then Move', 'Mail from Home', 'Reports 2026'):
            with self.subTest(name=name):
                short, whole = self.source / name.split()[0], self.source / name
                short.mkdir()
                whole.mkdir()
                def copy_to(folder):
                    return I.sys_('file', how='copy', n=1, to='Downloads/' + folder.name)

                class Retry(I.Brain):
                    def ask(self, text, on_text=None, picture=None):
                        super().ask(text, on_text, picture)
                        self.steps = [copy_to(whole), dict(do='done', say='Copied.')]

                self.r.L.brain = Retry([])
                reply = self.execute('Copy pines.txt to Downloads/' + name, copy_to(short))
                self.assertEqual(reply['status'], 'done', reply)
                self.assertEqual((whole / self.file.name).read_bytes(), b'forest')
                self.assertFalse(list(short.iterdir()))
                self.assertFalse(self.r.asked)

    def test_a_repeated_prefix_does_not_keep_retrying(self):
        for name in ('Plans', 'Plans 2026'):
            (self.source / name).mkdir()
        step = I.sys_('file', how='copy', n=1, to='Downloads/Plans')

        class Repeat(I.Brain):
            def ask(self, text, on_text=None, picture=None):
                self.steps = [step.copy()]
                super().ask(text, on_text, picture)

        self.r.L.brain = Repeat([])
        reply = self.execute('Copy pines.txt to Downloads/Plans 2026')
        self.assertEqual((reply['status'], reply['calls']), ('ask', 2), reply)
        self.assertIn('Plans 2026', reply['say'])
        self.assertEqual(list(self.source.rglob('*.txt')), [self.file])

    def test_shortened_paths_are_checked_at_the_parent_even_without_an_index(self):
        short, whole = self.source / 'Cut', self.source / 'Cut and Paste'
        self.r.L.order = self.r.L.spoken = 'Copy pines.txt to Downloads/Cut and Paste'
        step = I.sys_('file', how='copy', n=1, to='Downloads/Cut')
        for state in ('neither', 'whole', 'both'):
            if state == 'whole':
                whole.mkdir()
            if state == 'both':
                short.mkdir()
            with self.subTest(state=state):
                reply = self.execute(self.r.L.order, step.copy())
                self.assertFalse((short / self.file.name).exists())
                self.assertEqual(short.exists(), state == 'both')
                if state == 'both':
                    self.assertNotEqual(reply['status'], 'done', reply)
                    self.assertIn(str(whole), reply['say'])
                if state == 'neither':
                    self.assertNotIn('1. ', reply['say'])
                self.assertFalse(self.r.asked)
        whole.rmdir()
        self.r.L.order = self.r.L.spoken = 'Copy pines.txt to Downloads/Cut and set a timer for ten minutes'
        self.s.do_file(step, self.w)
        self.assertEqual((short / self.file.name).read_bytes(), b'forest')

    def test_later_names_do_not_extend_an_earlier_destination(self):
        other = self.source / 'Taxes'
        other.mkdir()
        self.s.files.dirs[str(other)] = []
        for more in ('and open the Taxes folder', 'and make a new folder', 'because the Downloads folder is full'):
            with self.subTest(more=more):
                self.execute('Copy pines.txt to my desktop ' + more, I.sys_('file', how='copy', to='Desktop', n=1))
                self.assertEqual(self.dest.read_bytes(), b'forest')
                self.dest.unlink()
        for target, first, second in [('Desktop and then to the Taxes folder', 'Desktop', 'Taxes'),
                                      ('the Taxes folder and to my desktop', 'Taxes', 'Desktop')]:
            with self.subTest(target=target):
                self.execute('Copy pines.txt to ' + target, *(I.sys_('file', how='copy', to=t, n=1) for t in (first, second)))
                for copy in (self.dest, other / self.file.name):
                    self.assertEqual(copy.read_bytes(), b'forest')
                    copy.unlink()

    def test_a_second_file_inherits_the_verb_not_the_first_destination(self):
        other = self.source / 'photo.jpg'
        other.write_bytes(b'picture')
        taxes = self.source / 'Taxes'
        taxes.mkdir()
        for more in ('put photo.jpg in the Taxes folder', 'the photo to the Taxes folder'):
            goal = 'Move pines.txt to my desktop and ' + more
            with self.subTest(more=more):
                self.s.found = [str(self.file), str(other)]
                self.execute(goal, I.sys_('file', how='move', to='Desktop', n=2))
                self.assertTrue(other.exists())
                self.assertFalse(self.r.asked)
                reply = self.execute(goal, I.sys_('file', how='move', to='Taxes', n=2))
                self.assertTrue((taxes / other.name).exists(), reply)
                self.assertEqual((taxes / other.name).read_bytes(), b'picture')
                (taxes / other.name).rename(other)
                self.r.asked.clear()

    def test_a_longer_name_in_another_action_is_not_the_source(self):
        other = self.source / 'pines final.txt'
        other.write_bytes(b'other')
        self.execute('Copy pines to my desktop and open pines final', I.sys_('file', how='copy', to='Desktop', n=1))
        self.assertEqual(self.dest.read_bytes(), b'forest')

    def test_an_unmatched_transfer_does_not_say_all_done(self):
        reply = self.execute('Copy pines.txt to Desktop', I.sys_('file', how='copy', to='Downloads', n=1),
                             dict(do='done', say='All done.'))
        self.assertNotIn('All done', reply['say'])
        self.assertFalse(self.dest.exists())

    def test_only_a_folder_on_disk_can_make_more_words_another_choice(self):
        for tail in ('because I need it for Ana', 'while I get coffee', 'real quick', 'as well', 'too'):
            self.s.found = [str(self.file)]
            with self.subTest(tail=tail):
                self.execute(f'Copy pines.txt to my desktop {tail}', I.sys_('file', n=1, how='copy', to='Desktop'))
                self.assertEqual(self.dest.read_bytes(), b'forest')
                self.dest.unlink()
        self.assertFalse(self.r.asked)

    def test_a_shorter_word_at_the_end_is_not_the_full_stem(self):
        for whole, short, order in (('Salt and Pepper', 'Pepper', 'Delete Salt and Pepper'),
                                    ('report final', 'report', 'Delete the final report')):
            file = self.source / f'{short}.txt'
            file.write_text('keep')
            (self.source / f'{whole}.txt').write_text('other')
            self.s.found = [str(file)]
            self.execute(order, I.sys_('file', n=1, how='delete'))
            self.assertFalse(self.r.asked)
            self.assertEqual(file.read_text(), 'keep')

    def test_a_name_cannot_lose_its_last_words_even_when_the_index_is_empty(self):
        for name in ('Reports 2026', 'Photos old', 'Clients A-M', 'Projects (new)'):
            short = name.split()[0]
            short_file = self.source / f'{short}.txt'
            short_file.write_text('mine')
            for target in (short, name):
                (self.source / target).mkdir()
            (self.source / f'{name}.txt').write_text('theirs')
            with self.subTest(name=name):
                self.s.found = [str(self.file)]
                self.execute(f'Move pines.txt to Downloads/{name}, please', I.sys_('file', n=1, how='move', to=f'Downloads/{short}'))
                self.assertEqual(self.file.read_bytes(), b'forest')
                self.assertFalse(list((self.source / short).iterdir()))
                self.s.found = [str(short_file)]
                self.execute(f'Copy {name} to Desktop', I.sys_('file', n=1, how='copy', to='Desktop'))
                self.assertFalse(list(self.desktop.iterdir()))
                self.assertFalse(self.r.asked)

    def test_namesakes_need_the_folder_before_the_first_action(self):
        other = self.source / 'Archive' / self.file.name
        other.parent.mkdir()
        other.write_bytes(b'other')
        self.s.found = [str(other), str(self.file)]
        step = I.sys_('file', how='copy', n=1, to='desktop')
        reply = self.execute('Copy pines to Desktop', step)
        self.assertEqual(reply['status'], 'ask', reply)
        for path in (other, self.file):
            self.assertIn(str(path), reply['say'])
        self.assertFalse(self.dest.exists())
        self.execute('Copy pines from Downloads to Desktop', step)
        self.assertFalse(self.dest.exists())
        self.execute('Copy pines from Downloads to Desktop', dict(step, n=2))
        self.assertEqual(self.dest.read_bytes(), b'forest')

    def test_choice_belongs_to_the_last_request_and_keeps_the_shown_order(self):
        other = self.source / 'Archive' / self.file.name
        other.parent.mkdir()
        other.write_bytes(b'other')
        old = self.source / 'earlier.txt'
        old.write_bytes(b'old')
        self.s.found = [str(old), str(self.file), str(other)]
        host = self.r.host
        with self.assertRaises(small.Which) as q:
            fileproof.guard(host, 'delete', [other], order='Delete pines.txt')
        self.assertIn(f'1. {self.file} or 2. {other}', str(q.exception))
        order = 'The second one user: Move earlier.txt to Old user: Delete pines.txt user: Yes'
        for wrong in (old, self.file):
            with self.assertRaises(pc.Unmatched):
                fileproof.guard(host, 'delete', [wrong], order=order)
        fileproof.guard(host, 'delete', [other], order=order)
        self.s.found = [str(other), str(old), str(self.file)]
        with self.assertRaises(small.Which):
            fileproof.guard(host, 'delete', [other], order=order)
        other.write_bytes(b'new contents')
        with self.assertRaises(pc.Unmatched):
            fileproof.guard(host, 'delete', [other], order=order)

    def test_description_constrains_open_delete_and_rename_before_their_cards(self):
        other = self.source / 'June invoice.txt'
        other.write_bytes(b'invoice')
        self.s.found = [str(self.file), str(other)]
        with patch.object(self.s, 'open') as opened:
            for how in ('open', 'delete', 'rename'):
                self.r.L.order = self.r.L.spoken = f'Set a timer and {how} the invoice' + (' to paid.txt' if how == 'rename' else '')
                with self.subTest(how=how), self.assertRaisesRegex(pc.Trouble, 'June invoice'):
                    self.s.do_file(dict(how=how, n=1, to='paid.txt' if how == 'rename' else ''), self.w)
            self.assertFalse(self.r.asked)
            opened.assert_not_called()
            self.r.L.order = 'Open the invoice'
            self.s.do_file(dict(how='open', n=2), self.w)
            opened.assert_called_once_with(str(other), None)

    def test_a_planner_cannot_rename_the_wrong_file_to_the_right_name(self):
        self.r.L.order = self.r.L.spoken = 'Send a reminder, rename Missing.txt to pines.txt and tell me the time'
        with self.assertRaises(pc.Trouble):
            self.s.do_file(dict(how='rename', n=1, to='pines.txt'), self.w)
        self.assertFalse(self.r.asked)
        self.assertEqual(self.file.read_bytes(), b'forest')

    def test_copy_and_write_cannot_substitute_another_project_file(self):
        other = self.source / 'needles.txt'
        other.write_bytes(b'branch')
        self.r.host.data = self.source / 'data'
        part = filework.Filework(self.r.host)
        part.roots = lambda: dict(downloads=self.source, desktop=self.desktop)
        self.s.found = [str(self.file), str(other)]
        self.r.L.order = 'Copy pines.txt to forest.txt'
        for source, target in ((other, 'forest.txt'), (self.file, 'woods.txt'), (self.file, 'Desktop/forest.txt')):
            with self.subTest(source=source, target=target), self.assertRaises(pc.Unmatched):
                part.copy(dict(to=target), source, self.source)
        self.r.L.order = 'Change forest to meadow in pines.txt'
        with self.assertRaises(pc.Unmatched):
            part.put(other, self.source, 'branch', 'meadow', b'branch')
        self.assertFalse(self.r.asked)
        self.assertEqual(other.read_bytes(), b'branch')
        self.r.L.order = 'Copy pines.txt to forest.txt'
        self.r.host.approve = lambda *args: True
        part.copy(dict(to='forest.txt'), self.file, self.source)
        self.assertEqual((self.source / 'forest.txt').read_bytes(), b'forest')

    def test_a_wrong_upload_or_save_over_never_reaches_the_chooser_or_card(self):
        other = self.source / 'needles.txt'
        other.write_text('wrong')
        self.s.found = [str(self.file), str(other)]
        picker = pickers.Pickers(self.r.host)
        picker.open = lambda *args: self.fail('opened a chooser for the wrong upload')
        self.r.L.order = self.r.L.spoken = 'Upload pines.txt'
        with self.assertRaises(pc.Unmatched):
            picker.file(dict(do='pick', n=2), self.w)
        for request in ('Replace pines.txt', 'Save needles.txt as pines.txt and replace the old copy',
                        'Save as needles.txt on my desktop and replace it'):
            self.r.L.order = self.r.L.spoken = request
            with self.subTest(request=request), self.assertRaises(pc.Unmatched):
                exactfile.Exactfile(self.r.host).free(other)
        self.assertFalse(self.r.asked)

    def test_media_jobs_must_use_the_named_input(self):
        other = self.source / 'needles.txt'
        other.write_text('wrong')
        self.s.found = [str(self.file), str(other)]
        self.r.host.data = self.desktop
        part = media.Media(self.r.host)
        part.job = lambda *args: self.fail('started a job with the wrong input')
        for act in ('zip', 'copy', 'rename'):
            self.r.L.order = self.r.L.spoken = f'{act} pines.txt'
            with self.subTest(act=act), self.assertRaises(pc.Unmatched):
                getattr(part, 'do_' + act)(dict(file=str(other), name='Result'), self.w)
        self.assertFalse(self.r.asked)
        self.assertEqual(other.read_text(), 'wrong')

    def test_a_named_editor_must_be_in_front_before_the_first_key(self):
        documents = [self.source / name for name in ('Minutes.txt', 'Memo.txt')]
        for path in documents:
            path.write_bytes(b'other')
        for app, kind in [('notepad.exe', I.Native), ('chrome.exe', I.Page), ('Code.exe', I.Page)]:
            for goal in ('Add a line to my minutes: Paul to bring the sign.', 'Put Paul into minutes.txt',
                         'In the minutes document write Paul', 'In notes 2.txt, type Paul',
                         'Add Paul to the note called Minutes', 'Write Paul in the Minutes tab',
                         'Add Paul to the file called Memo', 'In Memo.txt write Paul',
                         'Add Paul to the end of my minutes', 'In Documents/notes.txt type Paul'):
                w = kind(I.box('Text', focused=True, value='Ines'), app=app, title='*notes.txt - Editor')
                r = I.Rig(w, [I.into(1, 'Paul')], goal, files=list(map(str, documents)))
                with self.subTest(app=app, goal=goal):
                    self.assertEqual(w.rows[1]['value'], 'Ines')
                    self.assertEqual(r.reply['status'], 'ask', r.reply)
                    self.assertFalse(r.asked)
        for goal in ('Type Paul here', 'In this document write Paul', 'Type Paul', 'Type minutes.txt here',
                     'In notes.txt write Paul', 'Write Paul in the notes document'):
            w = I.Native(I.box('Text', focused=True), app='notepad.exe', title='*notes.txt - Editor')
            with self.subTest(goal=goal):
                I.Rig(w, [I.into(1, 'Paul')], goal)
                self.assertEqual(w.rows[1]['value'], 'Paul')

    def test_a_form_field_is_not_the_file_in_another_part(self):
        for action in ('rename notes.txt in my documents to old.txt', 'move notes.txt to Desktop',
                       'delete notes.txt', 'copy notes.txt to bills.txt'):
            for goal in (f'Put Rome into the City box and {action}', f'{action}, then put Rome into the City box'):
                for title in ('Shipping', 'report.txt - Draftpad'):
                    w = I.Page(I.box('City', focused=True), app='chrome.exe', title=title)
                    with self.subTest(goal=goal, title=title):
                        I.Rig(w, [I.into(1, 'Rome')], goal)
                        self.assertEqual(w.rows[1]['value'], 'Rome')

    def test_a_field_in_a_page_with_a_filename_title_is_still_a_field(self):
        for label, goal in [('Notes', 'Put Rome in Notes'), ('Message', 'Reply to minutes.txt with Rome'),
                            ('Email body', 'Add Rome to my notes in this email'), ('Subject', 'Reply to plans.txt with Rome')]:
            notes = self.source / 'notes.txt'
            notes.write_text('Keep')
            w = I.Page(I.box('Text', focused=True), I.box(label), title='Daily.txt - Browser')
            with self.subTest(label=label):
                I.Rig(w, [I.into(2, 'Rome')], goal, files=[str(notes)])
                self.assertEqual(w.rows[2]['value'], 'Rome')
                self.assertEqual(w.rows[1]['value'], '')
                self.assertEqual(notes.read_text(), 'Keep')

    def test_a_field_in_the_page_is_not_the_focused_editor(self):
        for label in ('Markdown editor', 'Document content', 'notes.txt', 'Message', 'Notes', 'Body', 'Comments', 'Description'):
            w = I.Page(I.box('Message'), I.box(label, focused=True), title='notes.txt - Draftpad')
            with self.subTest(label=label):
                I.Rig(w, [dict(do='type', text='Paul')], 'In minutes.txt type Paul')
                self.assertEqual(w.rows[2]['value'], '')

    def test_a_dash_inside_the_filename_is_not_the_program_suffix(self):
        for name in ('Q1 - Sales.txt', 'My Trip - Day 1.txt', 'Notes - May.txt', 'Board - Agenda.txt'):
            for actual in (name, name.split(' - ')[-1]):
                w = I.Native(I.box('Text', focused=True), app='notepad.exe', title=f'*{actual} - Notepad')
                with self.subTest(name=name, actual=actual):
                    I.Rig(w, [I.into(1, 'Paul')], f'In {name} type Paul')
                    self.assertEqual(w.rows[1]['value'], 'Paul' if name == actual else '')

    def test_an_untitled_editor_cannot_receive_a_named_edit(self):
        w = I.Native(I.box('Text', focused=True), app='notepad.exe', title='*Untitled - Notepad')
        r = I.Rig(w, [I.into(1, 'Paul')], 'In minutes.txt type Paul')
        self.assertEqual(w.rows[1]['value'], '')
        self.assertEqual(r.reply['status'], 'ask')

    def test_a_double_extension_is_not_a_shorter_document(self):
        for want, actual in [('notes.txt', 'notes.txt.md'), ('notes.txt.md', 'notes.txt'),
                             ('notes.txt.md', 'notes.txt.md'), ('notes.txt', 'notes.txt')]:
            w = I.Native(I.box('Text', focused=True), app='notepad.exe', title=actual + ' - Notepad')
            with self.subTest(want=want, actual=actual):
                I.Rig(w, [I.into(1, 'Paul')], f'In {want} type Paul')
                self.assertEqual(w.rows[1]['value'], 'Paul' if want == actual else '')

    def test_a_page_without_a_document_is_not_an_editor(self):
        w = I.Page(I.box('Text', focused=True), app='chrome.exe', title='Shipping')
        I.Rig(w, [I.into(1, 'Rome')], 'In directions.txt type Rome')
        self.assertEqual(w.rows[1]['value'], 'Rome')

    def open_plan(self):
        self.w = I.Native(I.box('Text', focused=True), title='Plan.txt - Notepad', app='notepad.exe')
        self.r = I.Rig(self.w, [], 'hello')
        self.r.host.system.files = self.s.files

    def test_only_a_full_filename_binds_without_other_evidence(self):
        self.open_plan()
        reply = self.execute('In the minutes document write Paul', I.into(1, 'Paul'))
        self.assertEqual(self.w.rows[1]['value'], 'Paul', reply)
        reply = self.execute('In minutes.txt write Mark', I.into(1, 'Mark'))
        self.assertEqual(self.w.rows[1]['value'], 'Paul', reply)
        self.assertEqual(reply['status'], 'ask')
        self.assertIn('minutes.txt', reply['say'])
        self.assertIn('Plan.txt', reply['say'])
        self.assertIn('new', reply['say'])

    def test_a_plain_name_can_be_another_open_document_or_a_real_file(self):
        for source in ('window', 'disk'):
            self.open_plan()
            self.r.host.system.windows = (lambda: [(8, 9, 'notepad.exe', 'minutes.txt - Notepad')]) if source == 'window' else list
            if source == 'disk':
                (self.source / 'minutes.txt').write_text('old')
            with self.subTest(source=source):
                reply = self.execute('In the minutes document write Paul', I.into(1, 'Paul'))
                self.assertEqual(self.w.rows[1]['value'], '', reply)
                self.assertEqual(reply['status'], 'ask')

    def test_an_app_or_a_purpose_does_not_name_a_document(self):
        for goal in ('Paste Paul into my notes app', 'Paste Paul into the note for tomorrow',
                     'Type Paul in my memo document', 'Type Paul in the memo file'):
            w = I.Native(I.box('Text', focused=True), app='notepad.exe', title='Plan.txt - Notepad')
            with self.subTest(goal=goal):
                I.Rig(w, [I.into(1, 'Paul')], goal)
                self.assertEqual(w.rows[1]['value'], 'Paul')

    def test_saving_the_sheet_is_not_its_name(self):
        w = I.Native(app='excel.exe', title='Accounts.xlsx - Excel')
        writes = []
        office = Fake(DO={'cells'}, serve=lambda step, w: writes.append(step['set']) or 'Written')
        r = I.Rig(w, [], 'hello', parts={'office': office})
        r.L.order = r.L.spoken = 'Set the fee of the Gull to 95 and save the sheet'
        r.L.serve(dict(do='cells', row=dict(Boat='Gull'), set=dict(Fee=95)), w)
        self.assertEqual(writes, [dict(Fee=95)])

    def test_a_tab_name_in_the_step_is_not_the_active_sheet(self):
        for active, on in [('Ledger', 'Budget'), ('Budget', 'Ledger'), ('Budget', 'Budget')]:
            writes = []
            office = Fake(DO={'cells'}, fits=lambda w: True, ask=lambda w, f, *a: f(Fake(sheet=1, title=lambda: active, names=lambda: ['Budget', 'Ledger'])),
                          serve=lambda step, w: writes.append(step['on']) or 'Written')
            w = I.Native(app='excel.exe', title='Accounts.xlsx - Excel')
            r = I.Rig(w, [], 'hello', parts={'office': office})
            r.host.office = office
            r.L.order = r.L.spoken = 'On the Budget sheet put 35 in A1'
            step = dict(do='cells', on=on, put=[[35]], at='A1')
            with self.subTest(active=active, on=on):
                if active == on:
                    r.L.serve(step, w)
                    self.assertEqual(writes, ['Budget'])
                else:
                    with self.assertRaises(small.Which):
                        r.L.serve(step, w)
                    self.assertFalse(writes)

    def test_the_editor_name_is_not_the_position_or_the_replacement_text(self):
        for goal in ('Write Rome in the open notes.txt window', 'Put Rome in the open file notes.txt',
                     'Add Rome to the end of notes.txt', 'Put Rome on a new line in notes.txt',
                     'Change London to Rome in notes.txt', 'I need you to put Rome in the file called notes.txt',
                     'Type Rome inside notes.txt', 'Append Rome onto notes.txt', 'For notes.txt, put in Rome',
                     'notes.txt: type Rome', 'In "Back to School.txt" type Rome'):
            want = 'Back to School.txt' if 'School' in goal else 'notes.txt'
            for name in (want, 'minutes.txt'):
                w = I.Native(I.box('Text', focused=True), title=f'{name} - Notepad', app='notepad.exe')
                with self.subTest(goal=goal, name=name):
                    I.Rig(w, [I.into(1, 'Rome')], goal)
                    self.assertEqual(w.rows[1]['value'], 'Rome' if name == want else '')

    def test_a_document_we_read_is_not_the_one_we_write(self):
        for goal in ('Put the first line of a.txt into b.txt', 'Open a.txt and write its text into b.txt',
                     'Add the numbers of a.txt to b.txt', 'Write hi in c.txt and bye in b.txt'):
            for name in ('a.txt', 'b.txt'):
                w = I.Native(I.box('Text', focused=True), title=f'{name} - Notepad', app='notepad.exe')
                with self.subTest(goal=goal, name=name):
                    I.Rig(w, [I.into(1, 'Paul')], goal)
                    self.assertEqual(w.rows[1]['value'], 'Paul' if name == 'b.txt' else '')

    def test_the_full_name_is_checked_even_with_a_preposition_in_the_title(self):
        for full in ('Back to School.txt', 'End of Summer.txt'):
            for name in (full, full.split()[-1]):
                w = I.Native(I.box('Text', focused=True), title=f'{name} - Notepad', app='notepad.exe')
                with self.subTest(full=full, name=name):
                    I.Rig(w, [I.into(1, 'Paul')], f'In {full} add Paul')
                    self.assertEqual(w.rows[1]['value'], 'Paul' if name == full else '')

    def test_writing_the_minutes_by_path_cannot_change_the_open_notes(self):
        self.r.host.data = self.source / 'data'
        part = filework.Filework(self.r.host)
        self.r.L.order = 'Add a line to my minutes: Paul to bring the sign.'
        with self.assertRaises(pc.Unmatched):
            part.put(self.file, self.source, 'forest', 'Paul', b'forest')
        self.assertFalse(self.r.asked)
        self.assertEqual(self.file.read_bytes(), b'forest')

    def test_results_must_fit_even_when_the_planner_searched_for_too_little(self):
        for name, request in (('Pepper.pdf', 'Copy Salt and Pepper.pdf'), ('invoice 42.pdf', 'Copy invoice 142'),
                              ('report.pdf', 'Copy Pictures/Downloads/report.pdf')):
            path = self.source / name
            path.write_bytes(b'wrong')
            self.s.found = [str(path)]
            self.r.L.order = self.r.L.spoken = f'Write milk on the list and {request} to Desktop and tell me the time'
            with self.subTest(name=name), self.assertRaises(pc.Trouble):
                self.s.do_file(dict(how='copy', to='Desktop'), self.w)
            self.assertFalse((self.desktop / name).exists())

    def test_a_description_needs_a_better_match_to_contradict_a_choice(self):
        bill = self.source / 'bill.pdf'
        bill.write_bytes(b'bill')
        invoice = self.source / 'May invoice.pdf'
        invoice.write_bytes(b'invoice')
        self.s.found = [str(bill), str(invoice)]
        self.r.L.order = self.r.L.spoken = 'Write milk on the list and copy the invoice to Desktop'
        with self.assertRaisesRegex(pc.Trouble, 'May invoice'):
            self.s.do_file(dict(how='copy', n=1, to='Desktop'), self.w)
        self.assertFalse((self.desktop / bill.name).exists())
        self.s.found = [str(bill)]
        self.s.do_file(dict(how='copy', n=1, to='Desktop'), self.w)
        self.assertEqual((self.desktop / bill.name).read_bytes(), b'bill')

    def test_a_kind_and_a_list_position_are_choices_too(self):
        pdf = self.source / 'report.pdf'
        pdf.write_bytes(b'right')
        self.s.found = [str(self.file), str(pdf)]
        for description in ('all PDFs', 'the newest PDF', 'the second one'):
            self.r.L.order = self.r.L.spoken = f'Copy {description} to Desktop'
            with self.subTest(description=description), self.assertRaises(pc.Trouble):
                self.s.do_file(dict(how='copy', to='Desktop', n=1), self.w)
            self.assertFalse(self.dest.exists())
            self.s.do_file(dict(how='copy', to='Desktop', n=2), self.w)
            dest = self.desktop / pdf.name
            self.assertEqual(dest.read_bytes(), b'right')
            dest.unlink()
            self.s.found = [str(self.file), str(pdf)]
        self.assertFalse(self.r.asked)

    def test_all_includes_the_unlisted_files_without_an_extra_question(self):
        for i in range(7):
            (self.source / f'cone{i}.txt').write_bytes(bytes([i]))
        self.s.every = [str(p) for p in self.source.glob('*.txt')]
        self.s.found = self.s.every[:5]
        self.r.L.order = self.r.L.spoken = 'Copy all of them to my desktop'
        step = I.sys_('file', how='copy', to='desktop', n='all')
        self.s.serve(step, self.w)
        self.assertEqual({p.name: p.read_bytes() for p in self.desktop.iterdir()},
                         {p.name: p.read_bytes() for p in self.source.glob('*.txt')})
        self.assertFalse(self.r.asked)
        self.assertIn('all 8', self.s.told(step))
        self.assertIn('5 were named', self.s.told(step))

    def test_copy_to_its_own_folder_is_not_a_request_for_a_numbered_duplicate(self):
        reply = self.quick('Copy pines.txt to Downloads')
        self.assertNotEqual(reply['status'], 'done', reply)
        self.assertEqual(list(self.source.glob('*.txt')), [self.file])

    def test_the_clipboard_and_a_planner_claim_are_not_the_destination(self):
        for end in ('done', 'answer'):
            reply = self.execute('Copy pines.txt to Desktop', I.sys_('clipboard'), dict(do=end, say='Copied pines.txt to Desktop.'))
            self.assertNotIn(reply['status'], ('done', 'answer'), reply)
            self.assertFalse(self.dest.exists())

    def test_other_apps_have_their_own_proof(self):
        goals = ('Move this email to documents', 'Move the card Files to Done', 'Rename this file tab to Budget',
                 'Copy the folder link to the chat', 'Extract the names from this file', 'Download Spotify',
                 'Download this video', 'Download the report as a PDF', 'Save this as report.txt',
                 'Copy the selection to the second sheet', 'Copy the file path to the chat',
                 'Copy this table to Excel', 'Save the file to GitHub', 'Move the file tab to the left', 'Save this in Excel')
        def complete(step, window):
            window.rows[1]['label'] = 'Complete'
        part = Fake(DO={'board'}, outcome='', unproven='', serve=complete)
        for app, kind in [('chrome.exe', I.Page), ('notepad.exe', I.Native)]:
            for goal in goals:
                with self.subTest(app=app, goal=goal), patch.dict(mandate.TABLE, board={'*': 'edit'}):
                    window = kind(I.item('Pending'), app=app)
                    r = I.Rig(window, [dict(do='board'), dict(do='done', say='Done.')], goal, parts={'board': part})
                    self.assertIn('Complete', window.read().text)
                    # a name that he gave is looked for on the disk, see files_kept.py
                    self.assertEqual(r.reply['status'], 'unproven' if app == 'notepad.exe' and goal.endswith('.txt') else 'done', r.reply)

    def test_the_download_itself_can_prove_an_otherwise_unconfirmed_click(self):
        goal = 'Save the file from this open page as letter.txt, would you?'
        for arrived in ('letter (2).txt', 'letter.txt'):
            with self.subTest(arrived=arrived):
                browser = I.Page(I.button('Download letter.txt'))
                browser.click = lambda row: (self.source / arrived).write_bytes(b'fresh')
                self.r.L.brain.steps = [I.click(1), dict(do='done', expect=['not on this page'])]
                reply = self.r.L.run(goal, browser, 2, self.desk)
                self.assertTrue((self.source / arrived).exists(), reply)
                self.assertEqual(reply['status'] == 'done', arrived == 'letter.txt', reply)

    def test_a_corrected_download_can_finish_when_the_page_does_not_change(self):
        goal = "Download the report as red.txt... actually, let's name it jade.txt."
        browser = I.Page(I.button('Download jade.txt'))
        browser.click = lambda row: (self.source / 'jade.txt').write_bytes(b'fresh')
        end = dict(do='done', say='Downloaded.')
        self.r.L.brain.steps = [I.click(1), end, end]
        reply = self.r.L.run(goal, browser, 3, self.desk)
        self.assertEqual((self.source / 'jade.txt').read_bytes(), b'fresh')
        self.assertEqual(reply['status'], 'done', reply)

    def test_a_local_sort_still_shows_the_plan_before_moving_anything(self):
        self.r.host.media = Fake(marked=lambda w: ([], self.source))
        (self.source / 'sky.png').write_bytes(b'cloud')
        import pywintypes, win32file
        old = pywintypes.Time(time.time() - 300)
        for path in (self.file, self.source / 'sky.png'):
            h = win32file.CreateFile(str(path), 0x100, 7, None, 3, 0, None)
            try:
                win32file.SetFileTime(h, old, old, old)
            finally:
                h.Close()
        reply = self.quick('Sort the files in this folder into subfolders by type')
        self.assertEqual((reply['status'], reply['calls'], len(self.r.asked)), ('declined', 0, 1), reply)
        self.assertIn('pines.txt', str(self.r.asked))
        self.assertIn('sky.png', str(self.r.asked))
        self.assertTrue(self.file.exists())
        self.assertTrue((self.source / 'sky.png').exists())

    def test_browser_download_does_not_require_a_picker(self):
        me = self.r.L
        browser = I.Page(I.button('Download'))
        me.steps = [I.click(1)]
        me.began = time.perf_counter() - 3
        goal = 'Download pines.txt to Downloads'
        self.assertFalse(fileproof.missing(me, goal, browser))
        self.assertTrue(fileproof.missing(me, 'Download pines.txt to Desktop', browser))
        self.file.rename(self.file.with_suffix('.crdownload'))
        self.assertTrue(fileproof.missing(me, goal, browser))
        self.file.write_bytes(b'')
        self.assertTrue(fileproof.missing(me, goal, browser))
        self.file.write_bytes(b'fresh')
        me.began = time.perf_counter() + 1
        self.assertTrue(fileproof.missing(me, goal, browser))

    def test_browser_download_checks_even_when_he_did_not_say_the_name(self):
        me = self.r.L
        browser = I.Page(I.button('Download'))
        me.steps = [I.click(1)]
        me.began = time.perf_counter() - 3
        goal = 'Download this report'
        self.assertFalse(fileproof.missing(me, goal, browser))
        (self.source / 'pines (2).txt').write_bytes(b'forest')
        self.assertTrue(fileproof.missing(me, goal, browser))
        self.assertFalse(fileproof.missing(me, 'Download pines (2).txt', browser))
        self.file.unlink()
        self.assertFalse(fileproof.missing(me, goal, browser))
        (self.source / 'other.txt').write_bytes(b'tree')
        self.assertTrue(fileproof.missing(me, goal, browser))

    def test_file_step_needs_proof_even_outside_explorer(self):
        self.w.app = 'notepad.exe'
        def another_app(step, window):
            self.dest.unlink()
        self.r.host.addons['board'] = Fake(DO={'board'}, outcome='', unproven='', serve=another_app)
        with patch.dict(mandate.TABLE, board={'*': 'edit'}):
            reply = self.execute('Copy pines.txt to Desktop', I.sys_('file', how='copy', to='Desktop'),
                                 dict(do='board'), dict(do='done', say='Copied it.'))
        self.assertNotIn(reply['status'], ('done', 'answer'), reply)
        self.assertFalse(self.dest.exists())
        self.assertTrue(self.file.exists())

    def test_misdirected_copy_is_taken_back_by_identity(self):
        wrong = self.source / 'pines - Copy.txt'
        other = self.source / 'pines (2).txt'
        other.write_bytes(b'forest')
        copy = system.pc.k.CopyFileExW
        with patch.object(system.pc.k, 'CopyFileExW', lambda a, b, *rest: copy(a, str(wrong), *rest)):
            with self.assertRaisesRegex(system.Trouble, 'took .*back'):
                self.s.carry(str(self.file), str(self.dest), False)
        self.assertFalse(wrong.exists())
        self.assertEqual(other.read_bytes(), self.file.read_bytes())

    def test_he_hears_about_the_corrected_copy(self):
        wrong = self.source / 'pines - Copy.txt'
        copy = system.pc.k.CopyFileExW
        with patch.object(system.pc.k, 'CopyFileExW', lambda a, b, *rest: copy(a, str(wrong), *rest)):
            reply = self.quick('Copy pines.txt to Desktop')
        self.assertNotEqual(reply['status'], 'done', reply)
        self.assertIn('took it back', reply['say'])
        self.assertFalse(wrong.exists())

    def test_misdirected_copy_with_his_changes_is_not_removed(self):
        wrong = self.source / 'pines - Copy.txt'
        copy, cleanup = system.pc.k.CopyFileExW, system.discard_duplicate
        def edited(*args):
            wrong.write_bytes(b'edited')
            return cleanup(*args)
        with patch.object(system.pc.k, 'CopyFileExW', lambda a, b, *rest: copy(a, str(wrong), *rest)), patch.object(system, 'discard_duplicate', edited):
            with self.assertRaisesRegex(system.Trouble, 'could not safely'):
                self.s.carry(str(self.file), str(self.dest), False)
        self.assertEqual(wrong.read_bytes(), b'edited')

    def test_move_does_not_accept_a_different_size(self):
        rename = os.rename
        def changed(a, b):
            rename(a, b)
            Path(b).write_bytes(b'x')
        with patch.object(os, 'rename', changed), self.assertRaises(system.Trouble):
            self.s.carry(str(self.file), str(self.dest), True)

    def test_unpack_where_asked_and_check_each_size(self):
        archive = self.source / 'plants.zip'
        with zipfile.ZipFile(archive, 'w') as z:
            z.writestr('pine.txt', b'forest')
        self.s.found = [str(archive)]
        self.r.L.order = 'Unpack plants.zip on my desktop'
        self.s.do_file(dict(how='unzip', to='desktop'), self.w)
        self.assertEqual((self.desktop / 'plants' / 'pine.txt').read_bytes(), b'forest')
        (self.desktop / 'plants' / 'pine.txt').write_bytes(b'x')
        self.assertTrue(fileproof.missing(self.r.L, self.r.L.order, self.w))
        extract = zipfile.ZipFile.extract
        def short(*args):
            out = extract(*args)
            Path(out).write_bytes(b'x')
            return out
        with patch.object(zipfile.ZipFile, 'extract', short), self.assertRaises(system.Trouble):
            tidy.unzip(str(archive))

    def test_save_as_and_download_verify_and_remember_the_exact_file(self):
        p = pickers.Pickers(self.r.host)
        p.open = lambda *a: Fake(at=1, box=1, type=None)
        p.confirm = lambda b, name, *a: Path(name).write_bytes(b'forest')
        goal = self.r.L.order = 'Save as Pine Grove.txt on the desktop'
        with patch.object(pickers, 'text', lambda h: 'Untitled.txt'), patch.object(pickers, 'until', lambda f, *a: f()):
            p.serve(dict(act='save', name='Pine Grove.txt'), self.w)
        self.assertFalse(fileproof.missing(self.r.L, goal, self.w))
        (self.desktop / 'Pine Grove.txt').write_bytes(b'x')
        self.assertTrue(fileproof.missing(self.r.L, goal, self.w))
        goal = self.r.L.order = self.r.L.spoken = 'Download pines.txt to Desktop'
        self.r.L.began = time.perf_counter() - 10
        p.serve(dict(act='download', then='copy', to='desktop'), self.w)
        self.assertEqual(self.dest.read_bytes(), b'forest')
        self.assertFalse(fileproof.missing(self.r.L, goal, self.w))
        self.dest.unlink()
        self.assertTrue(fileproof.missing(self.r.L, goal, self.w))

    def test_a_short_save_never_counts_as_the_whole_document(self):
        p = pickers.Pickers(self.r.host)
        p.open = lambda *a: Fake(at=1, box=1, type=None)
        p.confirm = lambda b, name, *a: Path(name).write_bytes(b'pine')
        self.r.L.order = 'Save this as Letter to Mom.txt on my desktop'
        with patch.object(pickers.saves, 'written', lambda h: 'pine woods'), patch.object(pickers, 'text', lambda h: 'Untitled.txt'), patch.object(pickers, 'until', lambda f, *a: f()):
            got = p.serve(dict(act='save', name='Letter to Mom.txt'), self.w)
        self.assertEqual(got.status, 'unsure')
        self.assertIn('could not verify', got)
        self.assertEqual((self.desktop / 'Letter to Mom.txt').read_bytes(), b'pine')

    def test_save_and_download_cannot_substitute_a_neighbor(self):
        p = pickers.Pickers(self.r.host)
        p.open = lambda *a: Fake(at=1, box=1, type=None)
        p.confirm = lambda b, name, *a: Path(name).write_bytes(b'')
        self.r.L.order = 'Save as pine.txt on the desktop'
        with patch.object(pickers, 'text', lambda h: 'Untitled.txt'), patch.object(pickers, 'until', lambda f, *a: f()):
            self.assertEqual(p.serve(dict(act='save', name='pine.txt', **{'in': 'desktop'}), self.w).status, 'unsure')
            self.assertFalse(p.did)
        self.r.L.order = 'Download pine.txt to Downloads'
        self.r.L.spoken = self.r.L.order
        self.r.L.began = time.perf_counter() - 10
        with self.assertRaises(system.Trouble):
            p.serve(dict(act='download', name='pine.txt'), self.w)
        self.assertFalse(p.did)


class SeveralParts(unittest.TestCase):
    """A file order beside something else, or beside another one. Each file goes where he sent that one."""
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.HOME = Path(temp.name).resolve()

    def tried(self, order, how, name, to, at="Downloads"):
        from types import SimpleNamespace
        places = {x.casefold(): [self.HOME / x] for x in ("Desktop", "Downloads", "Pictures", "Documents")}
        files, host = SimpleNamespace(places=places, where=lambda x: [self.HOME / x]), SimpleNamespace(order=order)
        paths = [str(self.HOME / at / name)]
        try:
            fileproof.check_source(host, files, how, paths)
            fileproof.check_folder(host, files, how, self.HOME / to, self.HOME / at, paths)
        except pc.Trouble:
            return False
        return True

    def test_a_file_and_something_else(self):
        for join in (" and then ", ", then ", " and "):
            for said in ("Move report.pdf from my downloads to my desktop" + join + "set a timer for 50 minutes", "Set a timer for 50 minutes" + join + "move report.pdf from my downloads to my desktop"):
                self.assertTrue(self.tried(said, "move", "report.pdf", "Desktop"), said)
                self.assertFalse(self.tried(said, "move", "other.pdf", "Desktop"), said)
                self.assertFalse(self.tried(said, "move", "report.pdf", "Pictures"), said)
                self.assertFalse(self.tried(said, "copy", "report.pdf", "Desktop"), said)

    def test_move_between_a_form_and_a_list(self):
        milk = "and add milk to my shopping list"
        orders = [f"{start} move report.pdf to my desktop {milk}" for start in (
            "In the City box put Rome, then", "In the shop put Rome into the City box, then",
            "In this form change the City to Rome, then", "In the shop change the total to 5, then",
            "On this page change the City to Rome and")]
        move = "then move report.pdf from my downloads to my desktop"
        orders.append(f"In this form put Rome into the City box, {move} {milk}")
        for start in ("Once you have put Rome into the City box", "When Rome is in the City box",
                      "After that", "With this form open, put Rome into the City box"):
            orders.extend(f"{start}, {move} {end}" for end in (milk, "then add call Ana to my to-do list"))
        for said in orders:
            with self.subTest(said=said):
                self.assertTrue(self.tried(said, "move", "report.pdf", "Desktop"))
                self.assertFalse(self.tried(said, "move", "other.pdf", "Desktop"))
                self.assertFalse(self.tried(said, "move", "report.pdf", "shopping list"))

    def test_joins_in_file_and_folder_names(self):
        for name in ("Salt and Pepper", "Back to School", "Now then Later", "Arts and Crafts", "Road to Rome"):
            (self.HOME / name).mkdir()
            for file, folder in ((name + ".pdf", "Desktop"), ("report.pdf", name)):
                target = f'"{folder}"' if " to " in folder else folder
                move = f"move {file} to {target}"
                for said in (move, f"In this form change the City to Rome, then {move} and add milk to my shopping list"):
                    with self.subTest(said=said):
                        self.assertTrue(self.tried(said, "move", file, folder))
                        self.assertFalse(self.tried(said, "move", "other.pdf", folder))
                        self.assertFalse(self.tried(said, "move", file, "Pictures"))

    def test_two_files_do_not_change_places(self):
        said = "Move report.pdf from my downloads to my desktop and then move photo.jpg from my downloads to my pictures"
        self.assertTrue(self.tried(said, "move", "report.pdf", "Desktop") and self.tried(said, "move", "photo.jpg", "Pictures"))
        self.assertFalse(self.tried(said, "move", "report.pdf", "Pictures") or self.tried(said, "move", "photo.jpg", "Desktop"))

    def test_a_copy_and_a_new_name(self):
        for join in (" and then ", ", then ", " and "):
            a, b = "copy photo.jpg from my downloads to my pictures", "rename offer.txt in my documents to deal.txt"
            for said in (a + join + b, b + join + a):
                self.assertTrue(self.tried(said, "copy", "photo.jpg", "Pictures"), said)
                self.assertFalse(self.tried(said, "copy", "photo.jpg", "Desktop") or self.tried(said, "copy", "offer.txt", "Pictures", "Documents"), said)
                self.assertEqual([o.how for o in map(fileproof.request, fileproof.split(said))], ["copy", "rename"] if said.startswith("copy") else ["rename", "copy"])

    def test_one_order_stays_one(self):
        for said in ("Move a.txt and b.txt to my desktop", "Copy notes.txt to Salt and Pepper", 'Move a.txt to "Copy and move it"', "Find a.pdf in downloads and move it to my desktop", "Move a.pdf to my desktop, no wait, to my documents"):
            self.assertEqual(len(fileproof.said(type("Host", (), dict(order=said)))), 1, said)

    def test_what_he_adds_about_another_part_is_no_part_of_the_folder(self):
        order = "Put Rome into the City box, then move report.pdf from my downloads to my desktop"
        for more in ("Actually, make the City Paris", "Leave the Phone empty", "Not Rome, Paris in the City box", "Wait, the City is Paris"):
            self.assertTrue(self.tried(f"{order} {more}", "move", "report.pdf", "Desktop"), more)
            self.assertFalse(self.tried(f"{order} {more}", "move", "report.pdf", "Pictures"), more)
        self.assertFalse(self.tried(order + " Actually, move it to my pictures", "move", "report.pdf", "Desktop"))
        for more in ("No, leave it there", "Wait, don't"):          # that can be about the file: it is not set aside as something else
            self.assertNotIn(more, fileproof.said(type("Host", (), dict(order=f"{order} {more}"))), more)

    def test_a_file_that_this_job_moved_is_still_the_one_he_named(self):
        with tempfile.TemporaryDirectory() as folder:
            places = {x: [Path(folder, x)] for x in ("desktop", "downloads", "pictures")}
            for x in places.values():
                x[0].mkdir()
            old, new = places["downloads"][0] / "report.pdf", places["desktop"][0] / "report.pdf"
            new.write_bytes(b"%PDF")
            me = Fake(file_results={}, file_trail={})
            files, host = Fake(places=places), Fake(order="Move report.pdf from my downloads to my pictures", terppilot=me)
            with self.assertRaisesRegex(pc.Trouble, "source folder"):
                fileproof.check_source(host, files, "move", [new])
            fileproof.record(host, "move", (p for p in [new]), [old])
            fileproof.check_source(host, files, "move", [new])
            (places["pictures"][0] / "report.pdf").write_bytes(b"another")
            with self.assertRaisesRegex(pc.Trouble, "source folder"):
                fileproof.check_source(host, files, "move", [places["pictures"][0] / "report.pdf"])

    def test_the_box_is_no_folder(self):
        said = "Move a.pdf to my desktop and put Rome in the City box"
        self.assertTrue(self.tried(said, "move", "a.pdf", "Desktop"))
        self.assertFalse(self.tried(said, "move", "b.pdf", "Desktop") or self.tried(said, "move", "a.pdf", "Pictures"))


if __name__ == '__main__':
    unittest.main()
