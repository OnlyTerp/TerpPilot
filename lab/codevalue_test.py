"""A number in the editor: ask about ties, never match a comment or part of an expression."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import codevalue


class Editor(unittest.TestCase):
    def test_scope(self):
        for ext, text in [
            ('json', '{"wolf": {"speed": 5}, "bear":{"speed": 5}}'),
            ('json', '[{"speed": 5,"name":"Wolf"},{"name":"Bear","speed": 5}]'),
            ('py', '# wolfSpeed = 5\nclass Wolf:\n    speed: int = 5\nclass Bear:\n    speed = 5'),
            ('py', 'creatures = {"wolf": {"speed": 5}, "bear": {"speed": 5}}'),
            ('cs', 'class Wolf { public float Speed = 5f; } /* wolfSpeed=5; */ class Bear { int Speed = 5; }'),
            ('cs', 'int wolfSpeed = 5; string notes = "wolfSpeed = 5";'),
            ('lua', 'local wolf = { speed = 5, count = 5 } -- wolf.speed = 5'),
            ('ini', ';wolfSpeed=5\n[Wolf]\nspeed=5\n[Bear]\nspeed=5'),
        ]:
            with self.subTest(text=text):
                hits = codevalue.find(text, ext, 'wolf speed')
                self.assertEqual(len(hits), 1)
                start, end = hits[0]
                self.assertEqual(text[start:end], '5')
                self.assertEqual(start, text.index('5', text.index('Wolf' if 'Wolf' in text and not text.startswith('[') else 'wolf')) if not text.startswith('[') else text.index('5'))

    def test_multiple(self):
        self.assertEqual(len(codevalue.find('{"a":{"hp":3}, "b":{"hp":4}}', 'json', 'hp')), 2)
        self.assertEqual(len(codevalue.find('{"hp":3,"hp":4}', 'json', 'hp')), 2)
        self.assertEqual(len(codevalue.find('wolf_speed=1\nwolfSpeed = 2', 'py', 'wolf speed')), 2)

    def values(self, text, ext, name):
        return [text[start:end] for start, end in codevalue.find(text, ext, name)]

    def test_outer_identity_stays_out_of_a_named_entity(self):
        for text in ['{"name":"Hero","enemies":[{"name":"Wolf","hp":5}]}',
                     '{"enemies":[{"hp":5,"name":"Wolf"}],"name":"Hero"}',
                     '{"name":"Hero","enemies":[{"id":2,"hp":5}]}']:
            with self.subTest(text=text):
                self.assertEqual(codevalue.find(text, 'json', 'hero hp'), [])
        self.assertEqual(self.values('{"name":"Hero","stats":{"hp":10}}', 'json', 'hero hp'), ['10'])

    def test_inner_identity_still_matches(self):
        text = '{"name":"Hero","enemies":[{"name":"Wolf","hp":5}]}'
        start = text.index('5')
        self.assertEqual(codevalue.find(text, 'json', 'wolf hp'), [(start, start + 1)])

    def test_nested_keys(self):
        for name in ['player hp', 'stats hp']:
            self.assertEqual(self.values('{"player":{"stats":{"hp":10}}}', 'json', name), ['10'])

    def test_ini_section_stays_on_its_line(self):
        text = '[player\nhp = 10\n'
        self.assertEqual(self.values(text, 'ini', 'hp'), ['10'])
        self.assertEqual(codevalue.find(text, 'ini', 'player hp 10 hp'), [])
        self.assertEqual(self.values('[player\nvals = [1, 2]\n[enemy]\nhp = 5\n', 'ini', 'enemy hp'), ['5'])
        self.assertEqual(self.values('[enemy]\nhp = 5\n[player\nhp = 10\n', 'ini', 'enemy hp'), ['5'])
        self.assertEqual(self.values('[player]\nhp = 10', 'ini', 'player hp'), ['10'])

    def test_unsupported_extension(self):
        for ext in ['js', 'ts', 'toml', 'yaml']:
            self.assertEqual(codevalue.find('x = 1', ext, 'x'), [])

    def test_identity_after_the_value(self):
        self.assertEqual(self.values('{"hp":5,"name":"Wolf"}', 'json', 'wolf hp'), ['5'])

    def test_not_a_literal(self):
        for text in ['speed == 4', 'speed = 4 + 3', 'speed = "4"', 'speedy = 4', '"""\nspeed=4\n"""']:
            self.assertFalse(codevalue.find(text, 'py', 'speed'))
        self.assertFalse(codevalue.find('{"speed":4', 'json', 'speed'))

    def test_utterance(self):
        self.assertEqual(codevalue.request('Please set the wolf speed to 3.5.'), ('wolf speed', '3.5'))
        self.assertEqual(codevalue.request('No, make that -7.'), ('', '-7'))
        self.assertEqual(codevalue.request('In this file, could you update Wolf_Speed to 24?'), ('Wolf_Speed', '24'))
        self.assertEqual(codevalue.request('Actually, use 25 instead of 24.'), ('', '25'))
        self.assertEqual(codevalue.request('Raise health for the wolf to 25.'), ('wolf health', '25'))
        self.assertIsNone(codevalue.request('Set a timer for 25'))
        for goal in ['type set health to 7', 'ask Claude to set health to 7', 'change hp to 7 then save', 'change speed to 8?', 'do not set speed to 7']:
            self.assertIsNone(codevalue.request(goal))


if __name__ == '__main__':
    unittest.main()
