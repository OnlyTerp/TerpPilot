"""Whole requests: no receipt can take the user's own later work with it."""
from here import ROOT
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, ROOT)
import filework
import undo


class Jobs(unittest.TestCase):
    def setUp(self):
        home = TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.root = Path(home.name)
        self.data = self.root / 'private'
        self.data.mkdir()
        self.terppilot = self
        self.addons = {}
        self.order = self.goal = 'undo that'
        self.cards = []
        self.past = undo.Past()
        self.past.begin()
        self.files = filework.Filework(self)
        self.files.roots = lambda: {'documents': self.root}
        self.files.where = lambda path: (self.root / Path(path).name, self.root)
        self.files.named = lambda *a: True

    def approve(self, what, *args):
        self.cards.append(what)
        return True

    def check(self):
        pass

    def make(self, name):
        path = self.root / name
        self.files.put(path, self.root, '', 'mine', None)
        return path

    def say(self, text):
        self.goal = self.order = text
        step = undo.asked(text)
        self.assertIsNotNone(step, text)
        return undo.take(self, step)

    def test_copy_edited_same_length_and_date(self):
        first = self.make('notes.txt')
        other = self.root / 'second.txt'
        self.files.copy(dict(to=other.name), first, self.root)
        old = other.stat().st_mtime_ns
        other.write_bytes(b'his!')
        os.utime(other, ns=(old, old))
        ok, said = self.say('undo that')
        self.assertTrue(other.exists(), 'his replacement was deleted')
        self.assertEqual(other.read_bytes(), b'his!')
        self.assertFalse(first.exists())
        self.assertFalse(ok)
        self.assertIn(other.name, said)
        self.assertEqual(len(self.cards), 1)

    def test_part_and_places(self):
        a, b, c = map(self.make, ['first.txt', 'table.csv', 'last.txt'])
        _, said = self.say('what did you change')
        self.assertIn(self.root.name, said)
        self.assertLess(said.index(c.name), said.index(a.name))
        self.assertTrue(self.say('undo only the last part')[0])
        self.assertEqual([p.exists() for p in (a, b, c)], [True, True, False])
        self.assertTrue(self.say('keep the table but undo the rest')[0])
        self.assertFalse(a.exists())
        self.assertEqual(b.read_bytes(), b'mine')

    def test_no_match_leaves_everything(self):
        a = self.make('notes.txt')
        self.assertFalse(self.say('keep the table but undo the rest')[0])
        self.assertTrue(a.exists())

    def test_changed_move(self):
        old, new = self.root / 'a', self.root / 'b'
        new.write_bytes(b'job')
        undo.files(self, [(old, new)], 'a')
        new.write_bytes(b'his')
        ok, said = self.say('undo that')
        self.assertFalse(ok)
        self.assertIn('b', said)
        self.assertEqual(new.read_bytes(), b'his')
        self.assertFalse(old.exists())

    def test_mixed(self):
        a = self.make('first.txt')
        self.past.add('mail', 'The mail is out.')
        b = self.make('second.txt')
        ok, said = self.say('undo that')
        self.assertFalse(ok)
        self.assertIn('mail is out', said)
        self.assertFalse(a.exists() or b.exists())

    def test_restart(self):
        self.past.attach(self)
        a = self.make('today.txt')
        self.past.begin()
        b = self.make('other.txt')
        self.past = undo.Past()
        self.past.attach(self)
        self.assertTrue(self.say('undo that')[0])
        self.assertTrue(a.exists())
        self.assertFalse(b.exists())
        self.past.clear(0)
        self.past = undo.Past()
        self.past.attach(self)
        self.assertFalse(self.past.jobs())
        self.assertTrue(a.exists())


if __name__ == '__main__':
    unittest.main()
