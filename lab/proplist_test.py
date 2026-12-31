"""Lists of properties beside a scene: what the brain is told, one changed and read back, and Studio without its own connection. Pure: a made-up list.
Real ones of both kinds, .NET and Qt, were read and written on a test machine by hand."""
from pathlib import Path
import sys
from types import SimpleNamespace as Box
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import mandate
import pc
import proplist
import roblox
import turnon


class Lists(unittest.TestCase):
    def setUp(self):
        self.there = dict(Name='Part1', Material='Concrete', Color='163, 162, 165', Transparency='0', Anchored='False', Mass='5.6', ApiKey='plum')
        self.window = Box(at=dict(window_id=5, pid=6), app='RobloxStudioBeta.exe')
        self.took = lambda name, text: self.there.__setitem__(name, text)

        def rows(window):
            return [proplist.Row('', k, v, None if k == 'Mass' else lambda text, k=k: self.took(k, text)) for k, v in self.there.items()]
        for what in (patch.object(proplist, 'rows', rows), patch.object(proplist.native, 'popups', lambda h: [])):
            what.start()
            self.addCleanup(what.stop)

    def test_the_brain_is_told(self):
        text = proplist.note(self.window)
        self.assertIn('"Material": "Concrete"', text)
        self.assertIn('{"do":"props"', text)
        self.assertNotIn('plum', text)

    def test_one_is_changed_and_read_back(self):
        self.assertEqual(proplist.change(self.window, 'transparency', 0.4)[1:], ('0', '0.4'))
        self.assertEqual(proplist.change(self.window, 'Anchored', 'on')[2], 'True')
        self.assertEqual(proplist.change(self.window, 'Material', 'Neon')[1:], ('Concrete', 'Neon'))

    def test_never_done_when_it_is_not(self):
        self.took = lambda name, text: None
        for name, value in (('Material', 'Neon'), ('Mass', '3'), ('Nope', '1'), ('ApiKey', 'x')):
            with self.assertRaises(pc.Trouble):
                proplist.change(self.window, name, value)

    def test_same(self):
        for a, b in (('0.4', '.40'), ('180, 20, 30', '180,20,30'), ('True', 'on'), ('Smooth Plastic', 'SmoothPlastic')):
            self.assertTrue(proplist.same(a, b.replace('.40', '0.40')), (a, b))
        for a, b in (('-1', '1'), ('4, 1, 2', '4, 1, 3'), ('Neon', 'Glass'), ('True', 'False'), ('10', '1, 0')):
            self.assertFalse(proplist.same(a, b), (a, b))

    def test_only_a_change_needs_his_order(self):
        self.assertEqual(mandate.can(dict(do='props', name='Material')), mandate.LOOK)
        self.assertEqual(mandate.can(dict(do='props', name='Material', value='Neon')), 'edit')
        self.assertTrue(mandate.left(Box(order='What is this made of?'), dict(do='props', name='Material', value='Neon')))

    def test_studio_without_its_connection(self):
        part = roblox.Roblox(Box(private=lambda: None, addons={}))
        said = lambda text: part.listed(roblox.request(text), self.window)
        with patch('undo.note'):
            self.assertIn('Concrete', said('What is this made of?'))
            self.assertIn('Neon', said('Make this neon'))
            self.assertEqual(self.there['Material'], 'Neon')
            self.assertIn('255, 0, 0', said('Make this red'))
            said('Anchor this')
            self.assertEqual(self.there['Anchored'], 'True')
        self.assertEqual(said('How big is this?'), '')
        self.assertEqual(said('Make this bigger'), '')

    def test_which_words_are_for_blenders_helper(self):
        window = Box(app='blender.exe', url='', title='Blender', at=dict(window_id=1, pid=1))
        for text in ('I need the cube red.', 'Can you paint the cube blue?', 'I want the box to look metallic.'):
            self.assertEqual(turnon.match(text, window), 'blender', text)
        for text in ('Could you make the cube twice as tall, please?', 'Delete the lamp.', 'Switch to wireframe.', 'Play the timeline.', 'Turn the volume down', 'What color is the cube?', 'Search for red cars', 'Add a subdivision modifier to the cube'):
            self.assertFalse(turnon.match(text, window), text)


if __name__ == '__main__':
    unittest.main()
