"""Screen names for the mouse, using only monitor rectangles."""
import sys
import unittest

from here import ROOT

sys.path.insert(0, ROOT)
from glide import screen_named, whereabouts
from pc import Trouble

MONITOR = dict(x=0, y=0, w=2560, h=1440)
LAPTOP = dict(x=320, y=1440, w=1920, h=1080)


class ScreenNames(unittest.TestCase):
    def test_laptop_centred_below(self):
        both = [MONITOR, LAPTOP]
        self.assertEqual(whereabouts(both, 400, 1500), "at the top left of the lower screen")
        self.assertEqual(whereabouts(both, 100, 100), "at the top left of the upper screen")

    def test_laptop_centred_above(self):
        both = [MONITOR, dict(LAPTOP, y=-1080)]
        self.assertEqual(whereabouts(both, 400, -1000), "at the top left of the upper screen")
        self.assertEqual(whereabouts(both, 100, 100), "at the top left of the lower screen")

    def test_stacked_screens_have_no_left_or_right(self):
        for x in (320, 0):
            both = [MONITOR, dict(LAPTOP, x=x)]
            for which in ("left", "right"):
                with self.subTest(x=x, which=which), self.assertRaisesRegex(Trouble, "your screens are one above the other"):
                    screen_named(both, which, 5, 5)

    def check_left_and_right(self, right):
        both = [right, MONITOR]
        self.assertEqual(whereabouts(both, 100, 100), "at the top left of the left screen")
        self.assertEqual(whereabouts(both, 2600, right["y"] + 50), "at the top left of the right screen")
        self.assertIs(screen_named(both, "left", 2600, right["y"]), MONITOR)
        self.assertIs(screen_named(both, "right", 5, 5), right)

    def test_side_by_side_at_different_heights(self):
        self.check_left_and_right(dict(LAPTOP, x=2560, y=300, h=1140))

    def test_touching_only_at_a_corner(self):
        self.check_left_and_right(dict(LAPTOP, x=2560))

    def test_other_screen_when_stacked(self):
        both = [MONITOR, LAPTOP]
        self.assertIs(screen_named(both, "other", 5, 5), LAPTOP)
        self.assertIs(screen_named(both, "other", 400, 1500), MONITOR)


if __name__ == "__main__":
    unittest.main()
