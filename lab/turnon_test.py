"""A local request across the add-on switch, isolated from real accounts and windows."""
import datetime
import os
import runpy
import shutil
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import Mock, patch

from here import ROOT, SCRATCH

profile = tempfile.TemporaryDirectory(dir=SCRATCH)
os.environ.update(TERPPILOT_SETUP=str(Path(profile.name) / 'setup.toml'), TERPPILOT_DATA=profile.name,
                  TERPPILOT_LAB='TurnOn', HF_HUB_OFFLINE='1')
sys.path.insert(0, ROOT)
import addressed_test
import app, choices, extras, hello, host, parts, tongue, turnon


def window(exe):
    title = 'example.py - Project - Visual Studio Code' if exe == 'Code.exe' else ''
    return Fake(app=exe, at=dict(window_id=41, pid=7), url='', title=title, term=None, snapshot=True)       # its contents have been read


CASES = {
    'hub': ('Code.exe', 'Why is the build red?', 'Review this PR', 'Retry the failed checks', 'Write the release notes'),
    'git': ('Code.exe', 'Which branch am I on?', 'Commit my changes', 'Am I behind origin?', 'Undo the last commit'),
    'editor': ('Code.exe', 'Go to line 42', 'Go to definition', 'Toggle a breakpoint', 'Find all references'),
    'blender': ('blender.exe', 'Bevel this edge', 'Check this mesh', 'Apply scale', 'Export this as GLB'),
    'roblox': ('RobloxStudioBeta.exe', 'Run the game', 'Anchor this part', 'Turn off can collide', 'Explain the error'),
    'engine': ('Godot_v4.exe', 'Run this scene', 'Export for Windows', 'Add a camera', 'Why did the game crash?'),
    'chores': ('explorer.exe', 'Fill this form from that PDF', 'Merge these PDFs', 'Rename by date and customer', 'Put these invoices in this sheet'),
    'office': ('Excel.exe', 'Total these by month', 'Highlight everything overdue', 'Make a chart of that', 'Which customer owes the most?'),
    'build': ('Code.exe', 'Run the tests', 'Build my project', 'Run only the tests that failed', 'Run the type checker'),
    'ports': ('Code.exe', 'What is running on port 3000?', 'Free port 4000', 'Which dev servers do I have running?', 'Which process is on port 80?'),
}


class Catalogue(unittest.TestCase):
    def test_forty_requests_off_and_on(self):
        s = Fake(host=Fake(addons={}))
        with patch.object(parts, 'now', return_value=dict(addons=dict(use=['privacy']), brain=dict(use='none'), thinker=dict(use='none'))):
            for name, (exe, *requests) in CASES.items():
                for text in requests:
                    with self.subTest(name=name, text=text):
                        pick = turnon.match(text, window(exe))
                        self.assertEqual(name, pick)
                        self.assertIsNotNone(turnon.offer(s, pick))
                        with patch.dict(s.host.addons, {name: object()}):
                            self.assertIsNone(turnon.offer(s, pick))

    def test_blender_only_in_its_own_window(self):
        for text in ('Add a cylinder', 'Switch to top view', 'Blender, add a UV sphere', 'Render a preview'):
            self.assertEqual(turnon.match(text, window('Blender.exe')), 'blender')
            self.assertFalse(turnon.match(text, window('Notepad.exe')))
        for text in ('Add a cone to the list', 'Show the front view of my car', 'Render a preview and publish'):
            self.assertFalse(turnon.match(text, window('Blender.exe')))

    def test_sixty_ordinary_requests(self):
        for text in (
            'Open Notepad', 'Type hello', 'Save this', 'Copy that', 'Paste it here',
            'Tell me a joke', 'Read the page', 'What time is it?', 'Play some music', 'Stop',
            'Turn off the PC', 'Set the volume to 40 percent', 'Lock the screen', 'Scroll down', 'Close the window',
            'What does Git mean?', 'How do I merge a PR?', 'Open GitHub', 'What is a mesh?', 'Learn Blender',
            'Search for why is the build red', 'Type bevel this edge', 'Write a story about a branch', 'Read my email', 'Open Excel',
            'Can you play chess?', 'New tab', 'Next page', 'Read the headline', 'Translate this into Spanish',
            'Show the weather', 'When is sunset?', 'Remind me to call Sam', 'Set a timer for five minutes', 'Start a meeting',
            'Go back', 'Make the font bigger', 'Print this', 'How are you?', 'Find my downloads',
            'Open VS Code', 'Open Roblox Studio', 'Tell me about Godot', 'Look up git status', 'Cancel that',
            'Help me build a site', 'Can you count to ten?', 'What is red?', 'Calculate 2 plus 2', 'Split the window',
            'Message Sam: run the tests', 'Search for pull requests', 'Open my calendar', 'Who wrote this article?', 'What can you do here?',
            'Draft a reply', 'Make this bold', 'Show me the desktop', 'Put this on the left', 'Read line 42',
        ):
            for exe in {group[0] for group in CASES.values()}:
                with self.subTest(text=text, app=exe):
                    self.assertFalse(turnon.match(text, window(exe)))
        for text in ('Go to definition', 'Bevel this edge', 'Run this scene', 'Merge these PDFs', 'Anchor this part'):
            self.assertFalse(turnon.match(text, window('notepad.exe')))

    def test_only_his_own_yes(self):
        rules = runpy.run_path(str(Path(__file__).parent / 'voice' / 'rules.py'))
        self.assertTrue(rules['an_addon_needs_its_own_yes']())

    def test_languages(self):
        self.assertEqual(set(turnon.languages()), set(tongue.ALL) | {'en'})
        for code in turnon.languages():
            with patch.object(tongue, 'code', code):
                self.assertTrue(turnon.later(turnon.phrases(code)['lines'][1]))
                self.assertIn('GitHub', turnon.question('hub', extras.MAY))
                tests, port = turnon.phrases(code)['also']
                self.assertEqual('build', turnon.match(tests, window('Code.exe')))
                self.assertEqual('ports', turnon.match(port.format(port=7348), window('Code.exe')))
                self.assertIn('7348', turnon.command(port.format(port=7348)))
                for i, name in enumerate(turnon.GROUPS):
                    for text in turnon.phrases(code)['examples'][3*i:3*i+3]:
                        with self.subTest(code=code, text=text):
                            self.assertEqual(name, turnon.match(text, window(CASES[name][0])))


class Request(unittest.TestCase):
    def setUp(self):
        f = addressed_test.Joined()
        self.addCleanup(f.doCleanups)
        f.setUp()
        s = self.s = f.s
        s.data, s.hands, s.standin, s.worker = f.h.data, None, None, threading.current_thread()
        self.enterContext(patch.object(parts, 'FILE', s.data / 'setup.toml'))
        self.enterContext(patch.object(parts, 'NOW', None))
        self.enterContext(patch.object(host, 'ADDONS', {}))
        self.enterContext(patch.object(choices, 'ADDONS', {}))
        self.enterContext(patch.object(app.privacy.names, 'shut', return_value=''))
        self.enterContext(patch.object(app.turnon, 'owner', return_value=7))
        self.enterContext(patch.object(app, 'full', return_value=False))
        parts.FILE.write_text('[brain]\nuse="none"\n[voice]\nuse="none"\n', 'utf-8')
        s.host = host.Host(s)
        s.shell_pid, s.outside = None, Fake(goals=0)
        s.introduce, s.new_brain = Mock(), Mock(return_value=Mock())
        s.switches = choices.Choices(Fake(session=s, data=s.data, stuck=None, push=s.push))
        self.front = window('Code.exe')
        s.desktop = s.host.desktop = Fake(current=lambda: self.front, front=41)
        s.wanted = Mock(return_value=True)
        self.enterContext(patch.object(app.Session, 'practising', False))
        s.tell = Mock()
        self.seen = []
        def run(text, page, *a, **k):
            self.seen.append((text, s.host.quick(text, page)))
            return dict(status='answer', say='Result', calls=0, steps=[])
        s.terppilot.run = run
        self.addCleanup(s.host.close)
        s.gone = False

    def send(self, text='why is the build red', local=True):
        s = self.s
        job = app.Errand()
        job.here = local
        s.jobs.put((s.epoch, text, [], job))
        with self.assertRaises(addressed_test.Complete):
            s.carry_out()
        return job.get_nowait()

    def test_privacy_card_requires_its_own_press(self):
        s = self.s
        del s.wanted
        s.room, s.worker, s.lastly = None, None, ''
        s.asking, s.showing = threading.Lock(), threading.RLock()
        self.enterContext(patch.object(turnon.pc, 'others', return_value=False))
        self.enterContext(patch.object(turnon, 'quiet', return_value=True))
        self.enterContext(patch.dict(app.access.wants, answer='rest'))
        cards = []
        def push(**m):
            if m['t'] == 'hold':
                cards.append(m)
                self.assertNotIn('dwell', m)
                s.pending['shown'] -= 60
                s.answer(True, 'voice')
                s.clicked(True, 'a previous card')
                self.assertFalse(s.pending['done'].is_set())
                s.clicked(True, m['of'])
        s.push = push
        turnon.offer_ahead(s, s.epoch)
        self.assertEqual(len(cards), 1)
        self.assertIs(parts.read()['privacy']['think_ahead'], True)

    def test_offer_and_resume(self):
        result = self.send()
        self.assertEqual(self.s.wanted.call_count, 1, (result, self.seen))
        self.assertIn('GitHub', self.s.wanted.call_args.kwargs['ask'])
        self.assertIn('programs', self.s.wanted.call_args.kwargs['ask'])
        self.assertEqual(parts.read()['addons']['extra'], ['hub'])
        self.assertEqual(len(self.seen), 1)
        self.assertEqual(self.seen[0][0], 'why is the build red')
        self.assertEqual(self.seen[0][1]['do'], 'hub')
        self.send()
        self.s.wanted.assert_called_once()

    def test_decline(self):
        self.s.wanted.return_value = False
        self.send()
        self.send('Review this PR')
        self.s.wanted.assert_called_once()
        self.assertEqual(self.seen, [('why is the build red', None), ('Review this PR', None)])
        self.assertNotIn('hub', self.s.host.addons)
        self.send('commit this with a good message')
        self.assertEqual(self.s.wanted.call_count, 2)

    def test_later(self):
        self.s.wanted.return_value = None
        self.send()
        self.assertFalse(self.s.host.addons)
        self.assertEqual(self.seen, [('why is the build red', None)])
        self.send()
        self.assertEqual(self.s.wanted.call_count, 2)

    def test_month(self):
        with patch.object(turnon.time, 'time', return_value=100) as clock:
            self.assertTrue(turnon.history(self.s, 'hub', delay=30 * turnon.DAY))
            clock.return_value += 30 * turnon.DAY - 1
            self.assertFalse(turnon.history(self.s, 'hub'))
            clock.return_value += 1
            self.assertTrue(turnon.history(self.s, 'hub'))

    def test_what_is_on_already_does_it(self):
        """No question about an add-on when a part that is on answers the same words, or does the same job."""
        import sums
        s = self.s
        s.host.addons['sums'] = sums.Sums(s.host)
        self.front = window('notepad.exe')
        self.send('How many ounces is 250 grams?')
        s.wanted.assert_not_called()
        self.assertEqual(self.seen[-1][1]['do'], 'sums')
        with parts.FILE.open('a', encoding='utf-8') as f:
            f.write('[addons]\nextra=["home", "phonenote", "repo"]\n')
        parts.NOW = None
        s.host.load({})
        self.assertLess({'home', 'phonenote', 'repo'}, set(s.host.addons))
        for text in ('Turn off the office lights', 'Send this to my phone: buy milk', 'Push a note to my phone that the bus is late', 'Which branch am I on?'):
            with self.subTest(text=text):
                self.send(text)
                s.wanted.assert_not_called()
        s.wanted.return_value = None
        self.send('Commit my changes')          # repo only looks
        s.wanted.assert_called_once()
        self.assertIn('Git', s.wanted.call_args.kwargs['ask'])

    def test_stop_while_loading(self):
        def interrupt(*args):
            self.s.epoch += 1
            return Mock()
        self.s.new_brain.side_effect = interrupt
        self.send()
        self.s.new_brain.assert_called_once()
        self.assertFalse(extras.switched(self.s.data))
        self.assertFalse(self.s.host.addons)
        self.assertFalse(self.seen)
        self.assertFalse(parts.read()['addons'].get('extra'))

    def test_ten_one_at_a_time(self):
        import engine, office
        ids = dict(roblox='Roblox', engine='Engine', chores='Chores', office='Office')
        self.enterContext(patch.object(host, 'ADDONS', ids))
        self.enterContext(patch.object(choices, 'ADDONS', ids))
        self.enterContext(patch.object(engine.Engine, 'at', return_value=Fake(engine='godot', ready=lambda: False)))
        self.enterContext(patch.object(office.Office, 'fits', return_value=True))
        self.enterContext(patch.object(office.Office, 'ask', side_effect=lambda window, fn, *args: fn(Fake(sheet=True))))
        with parts.FILE.open('a', encoding='utf-8') as f:
            f.write('[addons]\nleave_out=["roblox", "engine", "office", "chores"]\n')
        parts.NOW = None
        active = set()
        for name, (exe, text, *_) in CASES.items():
            with self.subTest(name=name):
                self.front = window(exe)
                self.send(text)
                active.add(name)
                self.assertEqual(set(self.s.host.addons), active)
                self.assertEqual(self.s.wanted.call_count, len(active))
                self.assertEqual(len(self.seen), len(active))
                self.assertEqual(self.seen[-1][0], text)
                self.assertEqual((self.seen[-1][1] or {}).get('do'), {'chores': 'chore', 'office': 'cells'}.get(name, name))

    def test_localized_continuation(self):
        self.front = window('blender.exe')
        with patch.object(tongue, 'code', 'es'):
            self.send('Bisela esta arista')
        self.assertIn('Acceso:', self.s.wanted.call_args.kwargs['ask'])
        self.assertEqual(self.seen[0][1]['do'], 'blender')

    def test_new_rights(self):
        for name in ('hub', 'git'):
            extras.switch(self.s.data, name, {'addon.toml': 'older'})
        with parts.FILE.open('a', encoding='utf-8') as f:
            f.write('[addons]\nextra=["hub", "git"]\n')
        parts.NOW = None
        self.s.wanted.return_value = False
        self.send()
        self.assertEqual(extras.switched(self.s.data)['hub'], {'addon.toml': 'older'})
        self.s.wanted.return_value = True
        self.send('Which branch am I on?')
        self.assertEqual(set(self.s.host.addons), {'git'})
        self.assertIn('files', self.s.wanted.call_args.kwargs['ask'])
        self.assertEqual(extras.switched(self.s.data)['git'], self.s.host.addons['git'].prints)
        self.assertEqual(extras.switched(self.s.data)['hub'], {'addon.toml': 'older'})

    def test_changed_while_asking(self):
        folder = self.s.data / 'addons' / 'hub'
        shutil.copytree(extras.PLACES[0] / 'hub', folder)
        def change(*a, **k):
            with (folder / 'addon.toml').open('a') as f:
                f.write('\n# different\n')
            return True
        self.s.wanted.side_effect = change
        with patch.object(extras, 'PLACES', [folder.parent]):
            self.send()
        self.s.wanted.assert_called_once()
        self.assertFalse(self.s.host.addons)
        self.assertFalse(extras.switched(self.s.data))

    def test_blender(self):
        self.front = window('blender.exe')
        self.send('Bevel this edge')
        self.assertEqual(self.seen[0][1]['do'], 'blender')

    def test_blender_every_order_that_the_add_on_reads(self):
        """What is new names these. In Blender each of them offers the add-on, and what is about something else does not."""
        at = window('blender.exe')
        for said in ('Give all the selected crates the same worn wood.', 'Blender, build a treasure chest that opens for Godot.', 'Number the selected meshes with prefix Rock, delete nothing.',
                     'Get the selected model under 10,000 triangles, no, 8,000.', 'Export a blue copy 1.5 meters tall as GLB.', 'Put the taxi in my level next to the house.',
                     'Export three GLB versions: red, gold and blue', 'Light this like evening and render a picture', 'Make this sword look worn'):
            with self.subTest(said):
                self.assertEqual(turnon.match(said, at), 'blender')
        for said in ('undo that', 'Save the file', 'What is this?', 'Write to Sam that I am late', 'put a chair on my shopping list', 'Play some jazz'):
            with self.subTest(said):
                self.assertNotEqual(turnon.match(said, at), 'blender')
        self.assertNotEqual(turnon.match('Give all the selected crates the same worn wood.', window('notepad.exe')), 'blender')

    def blender(self):
        import blender_setup
        self.front = window('blender.exe')
        self.enterContext(patch.object(turnon.native, 'kind', return_value='GHOST_WindowClass'))
        self.enterContext(patch.object(blender_setup, 'single'))
        self.enterContext(patch.object(blender_setup, 'ready', return_value=False))
        return self.enterContext(patch.object(blender_setup, 'install'))

    def test_its_words_are_read_also_after_the_add_on_was_on(self):
        import importlib.machinery
        folder = str(extras.PLACES[0] / 'blender')
        gone = [n for n in sys.modules if n.split('.')[0] == '_blender_words']
        turnon.blender.cache_clear()
        with patch.dict(sys.modules), patch.dict(sys.path_importer_cache, {folder: importlib.machinery.FileFinder(folder, (extras.Source, ['.py']))}):
            for n in gone:
                del sys.modules[n]
            self.assertEqual(turnon.match('Add a cone', window('blender.exe')), 'blender')
            self.assertEqual(turnon.match('Can you model a small wooden well', window('blender.exe')), 'blender')

    def blender_focus(self, after):
        import blender_setup
        self.front = window('blender.exe')
        native = self.enterContext(patch.object(blender_setup, 'native'))
        native.kind.return_value = 'GHOST_WindowClass'
        native.titles.return_value = [(41, 7, 'Blender')]
        native.u.GetForegroundWindow.side_effect = after
        self.enterContext(patch.object(blender_setup.privacy, 'program', return_value='blender.exe'))
        self.enterContext(patch.object(turnon.native, 'kind', return_value='GHOST_WindowClass'))
        self.enterContext(patch.object(blender_setup, 'ready', return_value=False))
        return self.enterContext(patch.object(blender_setup, 'install'))

    def test_blender_offer_after_the_typing_bar_lets_go(self):
        windows = iter([52, 52])
        install = self.blender_focus(lambda: next(windows, 41))
        self.send('Add a cone')
        self.s.wanted.assert_called_once()
        self.assertIn('helper', self.s.wanted.call_args.kwargs['ask'])
        install.assert_called_once()
        self.assertEqual(self.seen[0][1]['do'], 'blender')

    def test_blender_no_offer_over_new_typing(self):
        def writing():
            self.s.drafting = True
            return 41
        install = self.blender_focus(writing)
        self.send('Add a cone')
        self.s.wanted.assert_not_called()
        install.assert_not_called()
        self.assertFalse(self.seen)

    def test_blender_stop_while_the_bar_has_focus(self):
        def stopped():
            self.s.epoch += 1
            return 52
        install = self.blender_focus(stopped)
        self.send('Add a cone')
        self.s.wanted.assert_not_called()
        install.assert_not_called()
        self.assertFalse(self.seen)

    def test_blender_combined_card(self):
        install = self.blender()
        text = 'Move the selected mesh left by 4 units.'
        self.send(text)
        self.s.wanted.assert_called_once()
        self.assertIn('files', self.s.wanted.call_args.args[1])
        self.assertIn('helper', self.s.wanted.call_args.kwargs['ask'])
        self.assertIn('files', self.s.wanted.call_args.kwargs['ask'])
        install.assert_called_once()
        self.assertEqual(self.seen[0][0], text)
        self.assertEqual(self.seen[0][1]['do'], 'blender')

    def test_blender_without_helper(self):
        install = self.blender()
        self.s.wanted.return_value = False
        self.send('Add a plane')
        self.send('Switch to front view')
        self.s.wanted.assert_called_once()
        install.assert_not_called()
        self.assertNotIn('blender', self.s.host.addons)
        self.assertEqual(self.seen, [('Add a plane', None), ('Switch to front view', None)])

    def test_blender_stopped_during_card(self):
        install = self.blender()
        def leave(*args, **kwargs):
            self.s.epoch += 1
            return True
        self.s.wanted.side_effect = leave
        self.send('Add a plane')
        install.assert_not_called()
        self.assertFalse(self.seen)

    def test_blender_changed_scene(self):
        install = self.blender()
        title = self.enterContext(patch.object(turnon.native, 'title', return_value='Parcel - Blender'))
        def replace_scene(*args, **kwargs):
            title.return_value = 'Painting - Blender'
            return True
        self.s.wanted.side_effect = replace_scene
        self.send('Add a cylinder')
        self.s.wanted.assert_called_once()
        install.assert_not_called()
        self.assertFalse(self.seen)

    def test_blender_wrong_package(self):
        import blender_setup
        install = self.blender()
        changed = self.s.data / 'kit'
        changed.mkdir()
        for name in blender_setup.tomllib.loads(blender_setup.BUNDLE.read_text('utf-8'))['files']:
            if name != 'blender_props.py':
                shutil.copy(blender_setup.KIT / name, changed)
        with patch.object(blender_setup, 'KIT', changed):
            with self.assertRaisesRegex(turnon.pc.Trouble, 'missing'):
                turnon.before(self.s, 'blender', self.front, self.s.epoch)
            (changed / 'blender_props.py').write_bytes(b'print(42)')
            with self.assertRaisesRegex(turnon.pc.Trouble, 'changed'):
                turnon.before(self.s, 'blender', self.front, self.s.epoch)
        self.s.wanted.assert_not_called()
        install.assert_not_called()
        self.assertFalse(self.seen)

    def test_blender_complete_package(self):
        import ast
        import blender_setup
        import tomllib
        import zipfile
        install = self.blender()
        self.send('Add a cone')
        self.s.wanted.assert_called_once()
        install.assert_called_once()
        path = self.s.data / 'extension.zip'
        with zipfile.ZipFile(path, 'x') as archive:
            blender_setup.pack(archive, install.call_args.args[1])
        with zipfile.ZipFile(path) as archive:
            manifest = tomllib.loads(archive.read('blender_manifest.toml').decode())
            self.assertEqual(manifest['id'], 'terppilot')
            # Discover dependencies from the actual package, not from its file list.
            pending, seen = ['__init__.py'], set()
            while pending:
                name = pending.pop()
                if name in seen:
                    continue
                seen.add(name)
                tree = ast.parse(archive.read(name))
                for node in ast.walk(tree):
                    if isinstance(node, ast.ImportFrom) and node.level:
                        names = [node.module] if node.module else [a.name for a in node.names]
                        pending.extend(n + '.py' for n in names)
                    if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == 'bl_info':
                        version = '.'.join(map(str, ast.literal_eval(node.value)['version']))
                        self.assertEqual(version, manifest['version'])
            self.assertEqual(set(archive.namelist()), seen | {'blender_manifest.toml'})

    def test_first_sighting(self):
        s = self.s
        s.active, s.standing, s.playing, s.speaking, s.mode = None, None, False, False, ''
        s.ears, s.dictation, s.asking = Fake(talking=False), Fake(on=False), threading.Lock()
        s.at_work = Mock(return_value=True)
        s.wanted.return_value = None
        run = self.enterContext(patch.object(turnon.threading, 'Thread'))
        run.side_effect = lambda target, args, daemon: Fake(start=lambda: target(*args))
        appname = self.enterContext(patch.object(turnon.privacy, 'program', return_value='Code.exe'))
        self.enterContext(patch.object(turnon.pc, 'others', return_value=False))
        game = self.enterContext(patch.object(turnon.gaming.games, 'at', return_value=False))
        self.enterContext(patch.object(turnon.gaming, 'playing_now', return_value=False))
        day = self.enterContext(patch.object(turnon.datetime, 'date', wraps=datetime.date))
        day.today.return_value = datetime.datetime(2026, 1, 1).date()
        turnon.idle(s)
        s.at_work.return_value = False
        s.asked = (time.perf_counter(),) * 2      # right behind a job of his
        turnon.idle(s)
        s.wanted.assert_not_called()
        s.asked = (0, 0)
        with patch.dict(s.host.addons, {'gaming': Fake(on_air=True)}):
            turnon.idle(s)
        game.return_value = True
        turnon.idle(s)
        s.wanted.assert_not_called()
        game.return_value = False
        turnon.idle(s)
        appname.return_value = 'Blender.exe'
        turnon.idle(s)
        s.wanted.assert_called_once()
        day.today.return_value += datetime.timedelta(days=1)
        turnon.idle(s)
        self.assertEqual(s.wanted.call_count, 2)
        day.today.return_value += datetime.timedelta(days=1)
        turnon.idle(s)
        self.assertEqual(s.wanted.call_count, 2)
        self.assertFalse(s.host.addons)

    def test_stop(self):
        def stop(*a, **k):
            self.s.epoch += 1
            return True
        self.s.wanted.side_effect = stop
        self.send()
        self.s.wanted.assert_called_once()
        self.assertFalse(self.seen)
        self.assertFalse(self.s.host.addons)

    def test_changed_window(self):
        def leave(*args, **kwargs):
            self.s.desktop.front = 42
            self.assertTrue(kwargs['gone'].is_set())
            return True
        self.s.wanted.side_effect = leave
        self.send()
        self.s.wanted.assert_called_once()
        self.assertFalse(self.s.host.addons)
        self.assertFalse(self.seen)

    def test_contextual_examples(self):
        h = hello.Hello(self.s.host)
        for code in turnon.languages():
            with patch.object(tongue, 'code', code):
                for name in ('blender', 'editor', 'roblox', 'engine', 'office', 'chores'):
                    page = window(CASES[name][0])
                    result = h.serve(dict(act='ideas'), page)
                    self.assertEqual(len(h.given), 3)
                    for text in h.given:
                        self.assertIn(text, result, (code, result))

    def test_other_program(self):
        self.send(local=False)
        self.s.wanted.assert_not_called()
        self.assertFalse(self.s.host.addons)

    def test_ideas(self):
        h = hello.Hello(self.s.host)
        page = window('Blender.exe')
        result = h.serve(h.quick('what can you do here', page), page)
        self.assertIn('bevel', result.lower())
        self.assertIn('mesh', result.lower())
        self.assertIn('glb', result.lower())
        self.s.wanted.assert_not_called()


if __name__ == '__main__':
    unittest.main()
