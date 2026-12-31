"""A spoken correction during a drag. Real local turn, planner and hand; no desktop input."""
import threading
import time
import unittest
from unittest.mock import patch
from pauses_test import Call, EAR, app
from physical_input_test import Fake
from horizon_script import Script
import physical
import strokes
import sums          # noqa: F401  the host has loaded it long before a call. The one here is a stand-in, and loading it in the middle of the correction kept the hand from letting go


class DragTurn(unittest.TestCase):
    def test_leave_beta(self):
        first, correction = 'Move Beta and Alpha to the right.', 'No, leave Beta.'
        with patch.object(app.Session, 'work', lambda s: None), patch.object(app.Session, 'watch_orders', lambda s: None):
            earlier = Call((first, correction), 'local')          # his request came through the same ears before anything is dragged for it: what they need to look at words is ready by then
            now = time.perf_counter()
            earlier.s.turn_here(first, now - 1, now)
            earlier.s.state = 'over'
            call = Call((first, correction), 'local', think=.02, pace=.05)
        s, p = call.s, call.terppilot
        window = s.desktop.current()
        p.host = s.host
        s.host.s, s.host.terppilot = s, p
        hand = strokes.Strokes.__new__(strokes.Strokes)
        hand.host = s.host
        s.host.owner, s.host.quick = lambda op: hand if op == 'drag' else None, lambda *a: None
        def plan(prompt):
            if cards[2] == target:
                return [dict(do='done', say='Moved Alpha.')]
            return [{'do': 'drag', 'from': 2 if 'leave Beta' in prompt else 1, 'to': 3}, {'do': 'look'}]
        p.brain = Script(plan)
        head = s.going = app.Head(first)
        head.ended = time.perf_counter() - 2
        head.began, head.begun, s.active = head.ended - 1, True, first
        beta, alpha, target = (20, 24), (20, 80), (200, 50)
        cards, reads, drops, ends = {1: beta, 2: alpha}, [], [], []
        window.read = lambda: reads.append((len(drops), dict(cards)))
        window.describe = lambda: f'Beta and Alpha: {cards}. Target: {target}.'

        def hears():
            ends[0] = end = time.perf_counter() - EAR          # a timer that Windows wakes late is not the program's time
            s.turn_here(correction, end - .45, end)

        class Board(Fake):
            def send(self, event):
                super().send(event)
                if event[4] == 2:
                    self.card = next(n for n, xy in cards.items() if xy == self.at)
                    if not ends:
                        ends.append(0)
                        threading.Timer(.06 + EAR, hears).start()
                elif event[4] == 4:
                    cards[self.card] = self.at
                    drops.append((self.card, self.at, time.perf_counter() - ends[0]))
        board = Board()

        def drag(step, w):
            with physical.Session(7, hand.going, backend=board) as mouse:
                strokes.Real(mouse).stroke([cards[step['from']], target], 560, going=hand.going)
        hand.drag = drag
        result = p.run(first, window, 4, desktop=s.desktop, late=lambda: s.went_on(head))
        s.state = 'over'
        print('releases, seconds from words end:', drops, 'inspected:', reads, 'result:', result['status'], flush=True)
        if len(drops) != 2:
            print(call.log, result, s.piece, head.added, flush=True)
        self.assertTrue(drops, (result, call.log))
        self.assertLess(drops[0][2], .3)
        self.assertEqual([(i, at) for i, at, _ in drops], [(1, beta), (2, target)])
        self.assertEqual(cards, {1: beta, 2: target})
        self.assertFalse(board.keys)
        self.assertIn((1, {1: beta, 2: alpha}), reads)
        self.assertIn((2, {1: beta, 2: target}), reads)
        self.assertIn('leave Beta', p.brain.prompts[1])


if __name__ == '__main__':
    unittest.main()
