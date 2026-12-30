"""The pointers while several windows are read at once, with made-up windows: where they stand, how long they stay, and when they go. No screen, no browser.

    python lab/glance_test.py
"""
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]
import crewlook                                                         # noqa: E402
import tongue                                                           # noqa: E402


class Glance(unittest.TestCase):
    def setUp(self):
        self.boxes = {7: (0, 0, 800, 600), 8: (900, 0, 800, 600)}
        self.covered, self.his, self.film, self.sent, self.halted, self.busy = set(), [], None, [], False, set()
        for name, stand_in in dict(box=self.boxes.get, seen=lambda hwnd, x, y, ours=(): hwnd not in self.covered, his=lambda: list(self.his)).items():
            self.enterContext(patch.object(crewlook, name, stand_in))
        self.enterContext(patch.object(crewlook.stage, "film", lambda: self.film))
        self.enterContext(patch.object(crewlook.native.u, "GetDpiForWindow", lambda hwnd: 96))

    def look(self, windows=None):
        self.began = time.monotonic()
        g = crewlook.Glance(lambda **m: self.sent.append((time.monotonic() - self.began, m)), windows or {1: 7, 2: 8}, self.busy.__contains__, lambda: self.halted)
        self.addCleanup(self.over, g)
        return g

    def over(self, g):
        g.read()
        for t in threading.enumerate():
            if t.name == "glance":
                t.join(3)
                self.assertFalse(t.is_alive())

    def until(self, n, wait=3):
        end = time.monotonic() + wait
        while len(self.sent) < n and time.monotonic() < end:
            time.sleep(.005)
        return [m for _, m in self.sent]

    def gone(self):
        return [(at, m["who"], m["slowly"]) for at, m in self.sent if m.get("gone")]

    def test_press_keeps_its_colour_at_the_control_and_yields_to_his_cursor(self):
        self.began = time.monotonic()
        g = crewlook.Glance(lambda **m: self.sent.append((time.monotonic() - self.began, m)), {2: 8},
                            pressed=(1, (1110, 75, 1170, 115)))
        self.addCleanup(self.over, g)
        g.read()
        point = self.until(1)[0]
        self.assertEqual((point['x'], point['name'], point['down']), (1140, 'Coral', True))
        self.assertTrue(75 <= point['y'] < 95)          # keep the name above the text centred on this line
        self.assertFalse(any(point['room'][:2]))       # below it, the tag covers the next line
        self.assertTrue(any(point['room'][2:]))
        self.his = [(1138, 93, 1142, 97)]
        self.until(2)
        self.assertEqual(self.gone()[0][1], point['who'])
        self.assertLess(self.gone()[0][0], crewlook.LEAST)

    def test_a_short_read_is_seen_and_leaves_gently(self):
        g = self.look()
        g.read()                                # through before anything is on the screen
        self.until(4)
        self.assertEqual([m.get("says") for _, m in self.sent[:2]], ["Reading"] * 2)
        self.assertEqual(len(self.sent), 4)
        for at, _, slowly in self.gone():
            self.assertTrue(slowly)
            self.assertGreaterEqual(at, crewlook.LEAST)
            self.assertLess(at, crewlook.LEAST + .4)

    def test_each_goes_when_its_own_window_is_read(self):
        g = self.look()
        self.until(2)
        g.read(1)
        time.sleep(crewlook.LEAST + .3)
        self.assertEqual([who.rsplit("-", 1)[1] for _, who, _ in self.gone()], ["1"])
        g.read(2)
        self.until(4)
        self.assertEqual(len(self.gone()), 2)

    def test_stop_takes_them_away_at_once(self):
        g = self.look()
        self.until(2)
        g.read()                                # the reading is over, and they are only still to be seen
        self.halted, pressed = True, time.monotonic() - self.began
        self.until(4)
        self.assertEqual([slowly for *_, slowly in self.gone()], [False, False])
        self.assertLess(max(at for at, *_ in self.gone()) - pressed, .1)

    def test_his_mouse_and_his_writing_have_the_right_of_way(self):
        self.his = [(410, 15, 430, 39)]         # his mouse is where the pointer would stand
        self.look()
        first, second = self.until(2)[:2]
        self.assertFalse(crewlook.near((first["x"], first["y"], first["x"] + crewlook.TAG[0], first["y"] + crewlook.TAG[1]), self.his, 1))
        self.assertEqual((second["x"], second["y"]), (1236, 8))
        self.his = [(second["x"] + 60, second["y"] + 25, second["x"] + 80, second["y"] + 49)]           # and now he comes to the other one
        self.until(3)
        self.assertEqual([who for _, who, _ in self.gone()], [second["who"]])
        self.assertLess(self.gone()[0][0], crewlook.LEAST)

    def test_no_pointer_where_he_works_or_nothing_can_be_seen(self):
        self.covered.add(7)
        self.busy.add(8)
        self.look()
        time.sleep(.15)
        self.assertEqual(self.sent, [])

    def test_no_pointer_over_a_film(self):
        self.film = 7, dict(x=0, y=0, w=800, h=600)
        self.look({1: 7})
        time.sleep(.15)
        self.assertEqual(self.sent, [])

    def test_it_does_not_follow_a_window_that_he_moves_or_covers(self):
        self.look()
        self.until(2)
        self.boxes[7] = (50, 50, 800, 600)
        self.covered.add(8)
        self.until(4)
        time.sleep(.2)
        self.assertEqual(len(self.gone()), 2)
        self.assertEqual(len(self.sent), 4)

    def test_in_his_language(self):
        with patch.object(tongue, "code", "de"):
            self.look()
            self.assertEqual([(m["name"], m["says"]) for m in self.until(2)[:2]], [("Blau", "Lese"), ("Koralle", "Lese")])


if __name__ == "__main__":
    unittest.main()
