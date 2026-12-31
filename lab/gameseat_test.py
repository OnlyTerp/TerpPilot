"""Where the small game opens, on screens of every size with the bar anywhere on them, and when the bar takes it that he plays. No window.

    python lab/gameseat_test.py
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import gameseat


class Seat(unittest.TestCase):
    def test_nothing_of_the_game_lies_under_the_bar(self):
        for wide, high in (1024, 768), (1280, 720), (1280, 800), (1366, 768), (1920, 1080), (2560, 1440), (3840, 2160), (1080, 1920):
            for scale in 1, 1.25, 1.5, 1.75, 2:
                if wide / scale < 640 or high / scale < 480:
                    continue
                for size in 1, 1.5, 2:          # how big he made the bar
                    work = (-wide, 30, wide, high - round(48 * scale))
                    w, h = min(work[2], round(460 * scale * size)), min(work[3], round(190 * scale * size))
                    for x in 0, .5, 1:
                        for y in 0, .5, 1:
                            bar = work[0] + round((work[2] - w) * x), work[1] + round((work[3] - h) * y), w, h
                            box = gameseat.place(work, bar, scale)
                            where = f"{wide}x{high} at {scale}, bar {size} at {x}, {y}: {box}"
                            self.assertFalse(gameseat.hits(box, bar), where)
                            self.assertTrue(work[0] <= box[0] and box[0] + box[2] <= work[0] + work[2] and work[1] <= box[1] and box[1] + box[3] <= work[1] + work[3], where)
                            if size == 1 and y != .5:
                                self.assertGreaterEqual(box[2] / scale, 320, where)
                                self.assertGreaterEqual(box[3] / scale, 200, where)

    def test_it_is_as_large_as_it_wants_where_there_is_room(self):
        self.assertEqual(gameseat.place((0, 0, 2560, 1392), (1050, 1180, 460, 190), 1)[2:], gameseat.BEST)

    def told(self, looks, lives=None):
        """What is told and when, for these looks at it: ten in a second, one letter each. K: a key or a click in it, m: only the mouse moves, -: nothing."""
        now, said, looks = [0.0], [], list(looks)
        spot = [0]

        def look(window, mouse):
            what = looks.pop(0)
            spot[0] += what == "m"
            return what == "K" or what == "m" and mouse is not None, (spot[0], 0)
        gameseat.follow(1, lambda: bool(looks), lambda on: said.append((round(now[0], 1), on)), look, lambda: now[0], lambda s: now.__setitem__(0, now[0] + s))
        return said

    def test_he_plays_from_the_first_key_until_he_has_let_go_for_a_while(self):
        self.assertEqual(self.told("-" * 10 + "K" + "-" * 80), [(1.0, True), (6.0, False)])
        self.assertEqual(self.told("m" * 30), [])                                    # the mouse goes over it: that is no game yet
        self.assertEqual(self.told("K" + "m" * 90 + "-" * 80)[1:], [(14.0, False)])     # with the mouse alone, once it has begun
        self.assertEqual(self.told("K" * 5), [(0.0, True), (0.5, False)])                # the window is closed in the middle of it


if __name__ == "__main__":
    unittest.main()
