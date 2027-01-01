"""No desktop: what v0.5.3 did with its own hands is not handed to an agent that is not there or taken for a window."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import pc
import playtest
import settled
import system


class NoAgent(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.cards = []
        self.host = Box(data=self.root / 'data', addons={}, order='', said='', log=lambda *a, **k: None, private=lambda: None, say=lambda *a: None,
                        approve=lambda *a, **k: self.cards.append(a) or True, desktop=Box(known=lambda h: None, windows=lambda: []))
        self.part = playtest.Playtest(self.host)
        self.kind = 'term'
        self.part.front = lambda window: playtest.Place(str(self.root), self.kind, 7)
        self.host.terppilot = Box(window=Box(), guest=None)

    def fix(self, order):
        self.host.order = order
        self.part.serve(dict(do='loop', act='fix', text=order), Box())

    def test_git_jobs_stay_in_the_terminal(self):
        """Also with an agent on this PC: they are one line each."""
        with patch.object(playtest.accounts, 'find', lambda name: 'C:/agent.exe'):
            for order in ('Delete the git branch old-login', 'delete the branch called fix/menu', 'Please rename this git branch to billing',
                          'stash my changes', 'Create a new branch named dark-mode', 'show me the last three commits', 'git remote prune origin', 'undo the last commit'):
                with self.subTest(order=order), self.assertRaises(pc.Unmatched):
                    self.fix(order)
        self.assertFalse(self.cards)

    def test_code_still_goes_to_the_agent(self):
        for order in ('Add a commit button to the page', 'fix the merge conflict', 'make the branch menu wider', 'the login page is broken, fix it',
                      'create a function that lists branches'):
            t = playtest.plain(order)
            self.assertFalse(playtest.GIT_JOB.match(t) and not (playtest.CODE_JOB.match(t) or playtest.FIX.search(t)), order)

    def test_without_an_agent_the_old_way(self):
        with patch.object(playtest.accounts, 'find', lambda name: None):
            for self.kind in ('term', 'code', 'web', 'app'):
                with self.subTest(kind=self.kind), self.assertRaises(pc.Unmatched) as e, patch.object(self.part, 'prepare', lambda job, step, *a: self.part.choose(job, step)):
                    self.fix('Make the title bigger')
                self.assertIn('no coding agent', str(e.exception))
            self.assertFalse(self.cards)
            self.assertIn('never use loop fix', self.part.around())
            with self.assertRaises(pc.Trouble) as e, patch.object(self.part, 'prepare', lambda job, step, *a: self.part.choose(job, step)):
                self.fix('Tell Codex to make the title bigger')
            self.assertNotIsInstance(e.exception, pc.Unmatched)         # named: nobody else gets it
        with patch.object(playtest.accounts, 'find', lambda name: 'C:/agent.exe'):
            self.assertNotIn('never use loop fix', self.part.around())

    def test_no_step_of_ours_shuts_an_addon_out(self):
        """An add-on whose step name is taken already does not load any more."""
        import reader
        self.assertFalse(reader.Reader.DO & {p.name for p in (Path(__file__).resolve().parents[1] / 'addons').iterdir()})

    def test_a_refusal_holds_nothing_back(self):
        class NotMine(RuntimeError):
            untouched = True
        me = Box(runs=[], goal='delete the git branch old-login')
        for error, runs in ((NotMine('no'), 0), (RuntimeError('exit 1'), 1)):
            settled.broke(me, dict(do='git', act='new'), error)
            self.assertEqual(len(me.runs), runs)


class Scene(unittest.TestCase):
    def setUp(self):
        self.s = s = object.__new__(system.System)
        self.up = []
        s.windows = lambda: self.up
        s.kept, s.found = dict(done=[], layouts={}), []
        s.files = Box(places={})
        s.host = Box(order='', addons={})

    def quick(self, text, app, title):
        self.up = [(7, 1, app, title), (8, 2, 'Discord.exe', 'general - Discord'), (9, 3, 'chrome.exe', 'Lofi - YouTube - Google Chrome')]
        self.window = Box(app=app, title=title, at=dict(window_id=7))
        return self.s.quick(text, self.window)

    PLACES = (('blender.exe', r'crate.blend [C:\\work\\crate.blend] - Blender 4.5'), ('Godot_v4.5-stable_win64.exe', '(*) crate.tscn - Shop - Godot Engine'),
              ('RobloxStudioBeta.exe', 'Crate - Roblox Studio'), ('Photoshop.exe', 'crate.psd @ 50% (RGB/8)'), ('gimp-3.0.exe', 'crate - GIMP'))

    def test_a_thing_is_not_the_window(self):
        for app, title in self.PLACES:
            for text in ('put the crate in the middle', 'move the crate to the left', 'center the crate'):
                with self.subTest(app=app, text=text):
                    self.assertIsNone(self.quick(text, app, title))
                    self.s.host.order = text
                    for step in (dict(app='Crate', to='centre'), dict(to='centre')):
                        with self.assertRaises(pc.Trouble), patch.object(self.s, 'pick', side_effect=AssertionError('moved'), create=True):
                            self.s.do_snap(step, self.window)

    def test_windows_still_move(self):
        for app, title in self.PLACES:
            own = dict(blender='blender', Godot='godot', Roblox='roblox studio', Photo='photoshop', gimp='gimp')
            name = next(v for k, v in own.items() if app.startswith(k))
            for text, want in ((f'put {name} on the left', name), ('put discord on the left', 'discord'), ('put youtube on the right', 'youtube'), ('put this in the middle', None)):
                with self.subTest(app=app, text=text):
                    step = self.quick(text, app, title)
                    self.assertEqual((step['act'], step.get('app')), ('snap', want))
                    self.s.host.order = text
                    with self.assertRaisesRegex(AssertionError, 'moved'), patch.object(self.s, 'pick', side_effect=AssertionError('moved'), create=True):
                        self.s.do_snap(step, self.window)
        self.assertEqual(self.quick('put the budget in the middle', 'EXCEL.EXE', 'budget.xlsx - Excel')['app'], 'budget')


class AfterAFailedRun(unittest.TestCase):
    """What deletes is held after a red test, whichever of Windows' own words for it is typed."""
    def typed(self, text):
        me = Box(runs=[(('test', 'failed', 2), None)], retry_run=None, goal='run the tests and then clean up', guest=None, host=None, check=lambda: None, doubt=None, steps=[])
        settled.before(me, dict(do='type', text=text), Box(rows={}, term=Box(before=''), integrated=None))

    def test_every_way_to_delete_is_held(self):
        for text in ('rm -r old', 'del old.txt', 'Remove-Item old', 'rmdir /s /q old', 'rd /s /q old', 'RD old', 'erase old.txt', 'cd src && rd /s /q old', 'cmd /c rd /s /q old', 'cmd /c "rd old"', 'ri old -Recurse', 'dir; ri old'):
            with self.subTest(text=text), self.assertRaisesRegex(settled.Unsettled, "2 tests failed, so I didn't delete"):
                self.typed(text)

    def test_what_deletes_nothing_goes_on(self):
        for text in ('dir', 'git status', 'echo the 3 rd one', 'cd rd', 'type ri.txt', 'mkdir rd'):
            with self.subTest(text=text):
                self.typed(text)


if __name__ == '__main__':
    unittest.main()
