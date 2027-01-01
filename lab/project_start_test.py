"""One local request, one new folder, one agent. Program and browser tests use a disposable guest."""
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from agents_test import Agents, App, Host, Hub, agents, pc
import host
import projectrun


class Writer(App):
    def available(self):
        return True

    def new(self, text, *, cwd, **more):
        self.sent.append((Path(cwd), text))
        conv = super().new(text, cwd=cwd, **more)
        return dict(conv, extra=cwd)


class Projects(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.enterContext(patch.object(Path, 'home', return_value=self.home))
        self.enterContext(patch.object(agents.parts, 'stays', return_value=True))
        self.enterContext(patch.object(agents.native, 'locked', return_value=False))
        self.writer = Writer('codex', [])
        self.h = Host(yes=True)
        self.h.data = self.home / 'data'
        self.h.terppilot = SimpleNamespace(guest=False, halted=False)
        self.start()

    def start(self):
        self.a = Agents(self.h, Hub({'codex': self.writer}), file=self.h.data / 'agents_open.json')
        self.addCleanup(self.a.close)
        self.h.addons = {'agents': self.a}
        self.a.follow = lambda *a, **kw: self.a.save()  # no background polling of the scripted writer

    def request(self, raw='make me a landing page for my taco truck'):
        self.h.order = self.h.said = raw
        cards = self.h.asked
        step = host.Host.quick(self.h, agents.reflex.gist(raw), None)
        self.h.asked = cards
        self.assertIsNotNone(step, raw)
        return step

    def test_folder_and_request_only_after_one_yes(self):
        self.h.yes = False
        step = self.request()
        with self.assertRaises(pc.Declined):
            self.a.serve(step)
        self.assertFalse((self.home / 'Projects').exists())
        self.assertFalse(self.writer.sent)
        self.assertIn('taco', self.h.asked.pop())
        self.h.yes = True
        with self.assertRaises(pc.Trouble):
            self.a.serve(step)
        self.a.serve(self.request())
        self.assertEqual(len(self.h.asked), 1)
        (folder, body), = self.writer.sent
        self.assertTrue(folder.is_dir())
        self.assertIn('taco-truck', folder.name)
        self.assertIn(str(folder), self.h.asked[0])
        self.assertIn(self.h.said, body)
        self.assertIn('index.html', body)
        self.assertIn('publish', body)
        self.a.serve(self.request())
        self.assertNotEqual(folder, self.writer.sent[-1][0])

    def test_copied_request_stop_and_remote_cannot_send(self):
        step = self.request()
        with self.assertRaises(pc.Trouble):
            self.a.serve(dict(step))
        self.h.terppilot.guest = True
        with self.assertRaises(pc.Trouble):
            self.a.serve(step)
        self.h.terppilot.guest = False
        def stop(*args, **kwargs):
            self.h.terppilot.halted = True
            return True
        self.h.approve = stop
        with self.assertRaises(pc.Trouble):
            self.a.serve(self.request())
        self.assertFalse(self.writer.sent)
        self.assertFalse((self.home / 'Projects').exists())

    def test_next_day_missing_dependency_and_forget(self):
        self.a.serve(self.request('start a little platformer in Godot'))
        folder, body = self.writer.sent[0]
        self.assertIn('project.godot', body)
        site = folder / 'web'
        site.mkdir()
        (site / 'package.json').write_text('{"scripts":{"dev":"vite"},"devDependencies":{"vite":"*"}}')
        self.a.close()
        self.start()
        with patch('projectrun.tool', return_value='node.exe'):
            self.assertIn('npm install', self.a.serve(self.request('why will it not start')))
            lines = self.a.serve(self.request('where was I')).splitlines()
            self.assertEqual(len(lines), 3)
            self.assertIn(folder.name, lines[0])
            self.assertIn('npm install', ' '.join(lines))
        self.a.forget(0)
        self.assertIsNone(self.a.quick('where was i'))
        self.assertTrue(site.is_dir())

    def test_name_taken_during_approval(self):
        def taken(*args, **kwargs):
            (self.home / 'Projects' / 'moon-boots').mkdir(parents=True)
            return True
        self.h.approve = taken
        with self.assertRaises(pc.Trouble):
            self.a.serve(self.request('start a new Godot game called Moon Boots'))
        self.assertFalse(self.writer.sent)

    def test_approval_is_bound_to_the_start_file_and_folder(self):
        self.a.serve(self.request())
        folder, _ = self.writer.sent[0]
        page = folder / 'index.html'
        page.write_text('first')
        def changed(*args, **kw):
            page.write_text('second version')
            return True
        self.h.approve = changed
        with patch.object(projectrun.Preview, 'start') as run:
            self.assertIn('changed', self.a.serve(self.request('run my last project')))
            folder.rename(folder.with_name('old'))
            folder.mkdir()
            page.write_text('replacement')
            with self.assertRaisesRegex(pc.Trouble, 'replaced'):
                self.a.serve(self.request('open my last project and get it running'))
            run.assert_not_called()

    def test_only_the_approved_chat_can_offer_a_preview(self):
        self.a.serve(self.request())
        folder, _ = self.writer.sent[0]
        (folder / 'index.html').write_text('ready')
        self.h.wanted = lambda *a, **kw: self.h.asked.append(kw) or False
        receipt, _ = self.a.projects.pending
        reply = dict(receipt=dict(receipt), conv=dict(app='codex', title=folder.name), gone=threading.Event())
        with patch.object(projectrun.Preview, 'start') as run:
            self.assertFalse(self.a.projects.finish(reply))
            self.assertEqual(len(self.h.asked), 1)
            reply['receipt'] = receipt
            self.assertTrue(self.a.projects.finish(reply))
            self.assertIn('closed', self.h.spoken[-1])
            self.assertFalse(self.a.projects.finish(reply))
            self.assertEqual(len(self.h.asked), 2)
            self.assertTrue(self.h.asked[-1]['once'])
            run.assert_not_called()

    def test_missing_tools_do_not_launch_an_installer(self):
        self.a.serve(self.request())
        folder, _ = self.writer.sent[0]
        for name, code, tool in [('app.py', 'print(1)', 'Python'), ('server.js', '', 'Node.js'),
                                 ('package.json', '{"dependencies":{"x":"git+https://example.org/x"}}', 'Git')]:
            with self.subTest(tool=tool), patch('projectrun.tool', return_value=''):
                (folder / name).write_text(code)
                issue = self.a.serve(self.request('why will it not start'))
                self.assertIn(tool, issue)
                self.assertEqual(issue.count('install '), 1)
                (folder / name).unlink()
        self.assertEqual(len(self.h.asked), 1)

    def test_missing_module_is_called_by_its_whole_name(self):
        for name, said in {"ModuleNotFoundError: No module named 'flask_cors'": 'dependency flask_cors.', "No module named 'google.cloud'": 'dependency google.cloud.',
                           "Error: Cannot find module 'express'": 'dependency express.', "Cannot find module 'lodash/fp'": 'dependency lodash.',
                           "Cannot find package '@vitejs/plugin-react' imported from x": 'dependency @vitejs/plugin-react.', "Cannot find module '@scope/kit/deep'": 'dependency @scope/kit.'}.items():
            self.assertIn(said, projectrun.problem(name), name)

    def test_a_missing_file_of_his_own_is_no_dependency(self):
        for line, file in {"Cannot find module './config'": 'config', "Cannot find module '../lib/db.js'": 'db.js', r"Cannot find module 'C:\work\ada\app\server.js'": 'server.js',
                           "Cannot find module '/srv/app/main.js'": 'main.js'}.items():
            said = projectrun.problem(line + "\nRequire stack:\n- x")
            self.assertIn(f'its file {file}.', said, line)
            self.assertNotIn('dependency', said)
            self.assertNotIn('ada', said)

    def test_one_nested_project_not_two(self):
        self.a.serve(self.request())
        folder, _ = self.writer.sent[0]
        self.assertIn('no start file', self.a.serve(self.request('why will it not start')))
        for name in ('browser', 'other'):
            (folder / name).mkdir()
            (folder / name / 'index.html').write_text(name)
            if name == 'browser':
                self.assertIn('browser', self.a.serve(self.request('where was I')))
        self.assertIn('several', self.a.serve(self.request('run my last project')))
        self.assertEqual(len(self.h.asked), 1)

    def test_running_preview_must_answer_and_can_be_reopened(self):
        from urllib.error import HTTPError
        from urllib.request import urlopen
        self.a.serve(self.request())
        folder, _ = self.writer.sent[0]
        (folder / 'index.html').write_text('Orders today')
        (folder / 'private.txt').write_text('private')
        visited = []
        def go(url):
            with urlopen(url, timeout=2) as response:
                visited.append(response.read())
            with self.assertRaises(HTTPError) as blocked:
                urlopen(url + 'private.txt', timeout=2)
            self.assertEqual(blocked.exception.code, 404)
            return SimpleNamespace(url=url, at={'window_id': 1})
        self.h.desktop = SimpleNamespace(go=go)
        self.a.serve(self.request('run my last project'))
        self.assertIn('Running now', self.a.serve(self.request('where was I')))
        self.a.serve(self.request('show me the preview'))
        self.assertEqual(visited, [b'Orders today', b'Orders today'])
        self.assertEqual(len(self.h.asked), 2)

    def test_not_a_script_for_a_show_or_a_spreadsheet(self):
        for text in ('write me a script for my video about cats', 'make a tracker for my workouts',
                     'write a script for the intro', 'make a dashboard in excel', 'start a new game'):
            with self.subTest(text=text):
                self.assertIsNone(self.a.quick(text))

    def test_other_windows_and_old_projects_do_not_claim_pronouns(self):
        self.a.serve(self.request())
        sheet = SimpleNamespace(app='EXCEL.EXE', title='Expenses')
        for text in ('run it', 'run it again', 'start it up', 'why wont it open', 'what was i working on', 'where was i'):
            with self.subTest(text=text):
                self.assertIsNone(self.a.quick(text, sheet))
        self.a.projects.last['at'] -= 7 * 86400
        self.assertIsNone(self.a.quick('what was i working on'))
        self.assertIsNone(self.a.quick('why will it not start'))
        self.assertEqual(self.a.quick('run my last project', sheet).name, 'run')

    def test_planner_can_only_read_the_saved_project(self):
        self.a.serve(self.request())
        (self.writer.sent[0][0] / 'index.html').write_text('hello')
        self.h.order = self.h.said = 'How do I resume my coding project from the other day?'
        step = dict(do='agent', act='project', folder='C:/elsewhere', text='run it', name='run')
        summary = self.a.serve(step)
        self.assertIn(self.writer.sent[0][0].name, summary)
        self.assertEqual(len(summary.splitlines()), 3)
        self.assertEqual(len(self.h.asked), 1)
        self.assertIsNone(self.a.projects.preview)

    def test_run_in_front_belongs_to_playtest(self):
        import playtest
        self.a.serve(self.request())
        (self.writer.sent[0][0] / 'index.html').write_text('hello')
        loop = playtest.Playtest(self.h)
        self.h.addons = {'playtest': loop, 'agents': self.a}
        self.h.desktop = SimpleNamespace(go=lambda url: SimpleNamespace(url=url, at={'window_id': 5}))
        self.a.serve(self.request('run my last project'))
        self.assertEqual(loop.at.folder, str(self.writer.sent[0][0]))
        self.assertEqual(loop.at.kind, 'web')
        self.assertEqual(self.request('run it again')['do'], 'loop')

    def test_not_project_orders(self):
        for raw in ('make me a sandwich', 'start the game', 'open a website', 'show me the preview',
                    'why will it not start', 'where was I', 'make a website and publish it',
                    'create a tool then delete my files', 'do not make me a website'):
            self.assertIsNone(self.a.quick(raw.lower()), raw)


if __name__ == '__main__':
    unittest.main()
