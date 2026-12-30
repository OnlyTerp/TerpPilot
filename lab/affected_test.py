"""A narrow run must keep indirect users, all parts of a test, and checks outside the import graph."""
import testpc          # also when run as a file
import unittest

import affected


class Impact(unittest.TestCase):
    plan = ['files', 'explorer', 'voice/rules.py talk1', 'check_test.py', 'handsgate_test.py',
            'paint_test.py red', 'paint_test.py blue', 'tools_test.py', 'launch_test.py', 'plain_test.py']
    tree = {
        'src/shade.py': 'value = 4',
        'src/brush.py': 'def pick():\n    from shade import value\n    return value',
        'lab/mix.py': 'import sys, brush as tip',
        'lab/paint_test.py': 'from mix import tip',
        'lab/tools_test.py': 'import importlib\nimportlib.import_module(name)',
        'lab/launch_test.py': 'proc(ROOT / "shade.py")',
        'lab/plain_test.py': 'print(4)',
    }

    def choose(self, *files, tree=None, plan=None):
        impact = affected.trace(files, self.tree if tree is None else tree)
        return affected.select(impact, self.plan if plan is None else plan)

    def test_indirect_and_dynamic(self):
        self.assertEqual(self.choose('src/shade.py'), self.plan[:-1])

    def test_siblings_and_test_helpers(self):
        tree = self.tree | {'lab/plain_test.py': 'import paint_test'}
        chosen = self.choose('lab/paint_test.py', tree=tree)
        self.assertTrue(set(self.plan[:7] + ['plain_test.py']) <= set(chosen))
        self.assertNotIn('launch_test.py', chosen)

    def test_app_loader_cannot_select_unrelated_lab_scripts(self):
        tree = self.tree | {'src/host.py': 'importlib.import_module(plugin)', 'lab/plain_test.py': 'import host'}
        self.assertNotIn('plain_test.py', self.choose('lab/paint_test.py', tree=tree))
        self.assertIn('plain_test.py', self.choose('src/shade.py', tree=tree))

    def test_hidden_aliases_and_unmodelled_runtime(self):
        desktop = {'paint': 'paint_test.py', 'other': 'plain_test.py'}
        self.assertEqual(affected.select(affected.trace(['lab/paint_test.py'], self.tree), list(desktop), desktop), ['paint'])
        self.assertEqual(affected.select(affected.trace(['src/shade.py'], self.tree), list(desktop), desktop), list(desktop))

    def test_fall_back(self):
        for path in ('lab/check.py', 'src/unknown.py', 'src/brush.toml', 'src/pkg/__init__.py', 'lab/here.py'):
            with self.subTest(path=path):
                self.assertEqual(self.choose('src/shade.py', path), self.plan)
        self.assertEqual(self.choose('src/shade.py', tree=self.tree | {'lab/mix.py': 'if('}), self.plan)
        self.assertEqual(self.choose('src/shade.py', plan=['files', 'plain_test.py']), ['files', 'plain_test.py'])
        self.assertEqual(self.choose(), self.plan)


if __name__ == '__main__':
    unittest.main()
