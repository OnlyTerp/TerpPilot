"""Prepared actions through the ordinary local request and press gates."""
import json
import unittest
from unittest.mock import patch

from horizon_test import planner, pilot, rig


class Board(rig.Page):
    """Black to play after the opponent pushes g4. Accept only Qh4#."""
    def __init__(self):
        super().__init__(*(dict(label='Square ' + f + str(8 - y), at=(50*x, 50*y+50, 50*x+50, 50*y+100))
                           for y in range(8) for x, f in enumerate('abcdefgh')),
                         dict(role='Text', label="Opponent's turn", at=(0, 0, 400, 20)),
                         dict(role='Text', label='1.f3 e5', at=(0, 460, 400, 500)),
                         dict(role='Text', label='', at=(0, 21, 400, 41)), title='Chess against the computer')
        self.reply = None
        self.interrupt = None
        self.reject = False

    def read(self):
        if self.reply:
            self.rows[65]['label'] = 'Your turn'
            self.rows[66]['label'] += ' 2.' + self.reply
            self.reply = None
        return self

    def click(self, row):
        self.did.append(row['label'])
        if len(self.did) == 1:
            self.rows[67]['label'] = 'Selected ' + row['label']
            if self.interrupt:
                self.interrupt()
        elif self.did == ['Square d8', 'Square h4']:
            self.rows[67]['label'] = ''
            self.rows[65]['label'] = 'Black won by checkmate'
            if not self.reject:
                self.rows[66]['label'] += ' Qh4#'


class QuickTurns(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(pilot.pc, 'covers', return_value=False))
        self.enterContext(patch.object(pilot.gaming, 'closed', return_value=None))

    def play(self, board, reply='g4', answer='g2g4:d8h4', interrupt=None):
        def plan(text):
            if len(p.brain.prompts) > 1 or 'g2g4' not in text:
                return [dict(do='fail', say='No prepared move')]
            board.reply = reply
            return json.dumps(dict(do='answer', say=answer))
        p, d = planner(board, plan)
        if interrupt:
            board.interrupt = lambda: interrupt(p)
        return p.run('Play against the computer', board, pilot.LOCAL_TURNS, d)

    def test_prepares_while_waiting_and_checks_the_actual_mate(self):
        w = Board()
        r = self.play(w)
        self.assertEqual(w.did, ['Square d8', 'Square h4'], r)
        self.assertEqual((r['calls'], r['status']), (1, 'done'), r)

    def test_an_unexpected_reply_or_illegal_choice_is_not_played(self):
        for args in (dict(reply='g3'), dict(answer='g2g4:d8g3'), dict(answer='g2g4:d8h4 g2g4:e8e7')):
            w = Board()
            self.play(w, **args)
            self.assertEqual(w.did, [])

    def test_prose_is_not_a_move_and_repeating_the_same_question_is_not_a_repair(self):
        w = Board()
        w.rows[65]['label'] = 'Your turn'
        w.rows[66]['label'] = '1.f3 e5 2.g4'
        # A deterministic model repeats a long explanation on the same input.
        # Only a new offer can get a usable selection, never extract a move
        # (even a legal one) from its earlier discussion.
        def plan(text):
            if text == p.brain.prompts[0]:
                return "I was considering d8f6 but I haven't decided yet."
            return json.dumps(dict(do='answer', say='d8h4'))
        p, d = planner(w, plan)
        r = p.run('Play against the computer', w, pilot.LOCAL_TURNS, d)
        self.assertEqual((r['status'], r['calls'], w.did), ('done', 2, ['Square d8', 'Square h4']), r)

    def test_selection_can_follow_a_wrapped_move_list_but_not_another_panel(self):
        for x, expected in ((0, ['Square d8', 'Square h4']), (650, ['Square d8'])):
            w = Board()
            w.rows[65]['at'] = (0, 460, 400, 480)
            w.rows[66]['at'] = (0, 480, 400, 540)
            w.rows[67]['at'] = (x, 540, x + 400, 560)
            self.play(w)
            self.assertEqual(w.did, expected)

    def test_result_is_not_proof_of_the_intended_move(self):
        w = Board()
        w.reject = True
        r = self.play(w)
        self.assertEqual(len(w.did), 2)
        self.assertEqual((r['status'], r['calls']), ('unverified', 1))

    def test_stop_or_a_changed_board_after_selection_blocks_destination(self):
        for event in (lambda p: setattr(p, 'halted', True), lambda p: w.rows[66].update(label='1.f3 e5 2.g3'),
                      lambda p: w.rows[40].update(label='Send'), lambda p: setattr(w, 'url', 'https://other.invalid')):
            w = Board()
            r = self.play(w, interrupt=event)
            self.assertEqual((r['calls'], w.did), (1, ['Square d8']))

    def test_mouse_takes_over_even_without_a_click(self):
        import activity
        w = Board()
        watch = activity.Watch()
        watch.ready = True
        def plan(text):
            watch.pointer += 1
            w.reply = 'g4'
            return json.dumps(dict(do='answer', say='g2g4:d8h4'))
        p, d = planner(w, plan)
        p.activity = watch
        result = p.run('Play against the computer', w, pilot.LOCAL_TURNS, d)
        self.assertEqual((result['status'], w.did), ('stopped', []))

    def test_blank_opening_record_is_not_a_starting_position_guess(self):
        w = Board()
        w.rows[65]['label'] = 'Your turn'
        w.rows[66]['label'] = ''
        p, d = planner(w, lambda _: [dict(do='ask', say='Which colour are you?')])
        r = p.run('Play against the computer', w, pilot.LOCAL_TURNS, d)
        self.assertEqual((r['status'], w.did), ('ask', []), r)
        self.assertIn('Which colour', r['say'])

    def test_whole_board_shift_before_play_must_preserve_the_turn_and_all_squares(self):
        for whole in (True, False):
            w = Board()
            w.rows[65]['label'] = 'Your turn'
            w.rows[66]['label'] = '1.f3 e5 2.g4'
            def plan(text):
                for row in w.body if whole else [w.rows[65]]:
                    left, top, right, bottom = row['at']
                    row['at'] = left, top+19, right, bottom+19
                return json.dumps(dict(do='answer', say='d8h4'))
            p, d = planner(w, plan)
            r = p.run('Play against the computer', w, pilot.LOCAL_TURNS, d)
            self.assertEqual(w.did, ['Square d8', 'Square h4'] if whole else [], r)

    def test_panel_translates_as_the_first_click_paints_the_clock(self):
        w = Board()
        def clock(p):
            for row in w.body:
                left, top, right, bottom = row['at']
                row['at'] = left, top+19, right, bottom+19
        r = self.play(w, interrupt=clock)
        self.assertEqual((w.did, r['status']), (['Square d8', 'Square h4'], 'done'))

    def test_new_layout_after_a_confirmed_move_rejoins_play_with_fresh_evidence(self):
        class Moving(Board):
            def click(self, row):
                self.did.append(row['label'])
                if len(self.did) % 2:
                    self.rows[67]['label'] = 'Selected ' + row['label']
                else:
                    self.rows[67]['label'] = ''
                    self.rows[65]['label'] = "Opponent's turn" if len(self.did) == 2 else 'White won by checkmate'
                    self.rows[66]['label'] += ' 3.Qh5' if len(self.did) == 2 else ' 4.Qxf7#'
        w = Moving()
        w.rows[65]['label'] = 'Your turn'
        w.rows[66]['label'] = '1.e4 e5 2.Bc4 Nc6'
        def plan(text):
            if 'Pick one legal move' in text:
                return json.dumps(dict(do='answer', say='d1h5'))
            if 'Opponent to play.' in text:
                w.rows[65]['label'] = 'Your turn'
                w.rows[66]['label'] += ' Nf6'
                w.rows[1]['at'] = (1, 50, 50, 100)
                return json.dumps(dict(do='answer', say='g8f6:h5h4'))
            if '3.Qh5 Nf6' not in text or 'Steps that already ran' not in text:
                return [dict(do='fail', say='Where is the last move?')]
            return [dict(do='click', id=32 if len(w.did) == 2 else 14), dict(do='look')]
        p, d = planner(w, plan)
        r = p.run('Play against the computer', w, pilot.LOCAL_TURNS, d)
        self.assertEqual(w.did, ['Square d1', 'Square h5', 'Square h5', 'Square f7'], r)
        self.assertEqual((r['status'], len(r['steps'])), ('done', 4), r)

    def test_disconnected_or_contradictory_board_goes_to_normal_planning(self):
        for change in (lambda w: w.rows[66].update(at=(800, 460, 1200, 500)),
                       lambda w: w.rows[4].update(label='Square d8, white queen'),
                       lambda w: w.rows[66].update(label='2.e5')):
            w = Board()
            change(w)
            p, d = planner(w, lambda _: [dict(do='ask', say='Which board?')])
            r = p.run('Play against the computer', w, pilot.LOCAL_TURNS, d)
            self.assertEqual((r['status'], r['calls'], w.did), ('ask', 1, []), r)
            self.assertIn('Play against the computer', p.brain.prompts[0])

    def test_page_status_text_is_not_a_clickable_row(self):
        class Page(rig.Page):
            body = [dict(role='Text', label='Building...', at=(20, 30, 90, 50), id=7, value='', focused=False)]
            def scroll(self, way, at=None):
                self.did.append(way)
        w = Page()
        p, d = planner(w, lambda _: [dict(do='fail', say='No plan')])
        def change(*a, **k):
            w.body[0].update(label='Build succeeded', at=(20, 30, 160, 50))
        with patch('fresh.wait_for_change', change):
            r = p.run('Scroll down when the build finishes', w, pilot.LOCAL_TURNS, d)
        self.assertEqual((r['calls'], w.did), (0, ['down']), r)

    def test_no_consequential_continuations(self):
        from quick_turn import prepare
        w = rig.Page(dict(role='Text', label='Building...'))
        for action in ('send', 'pay', 'publish', 'delete', 'scroll down and send', 'tell me then publish'):
            self.assertIsNone(prepare(w, 'When the build finishes, ' + action))

    def test_please_at_the_end_is_not_part_of_the_condition(self):
        from quick_turn import order, prepare
        for said in ('tell me when the build is done', 'Please tell me when the build is done.', 'Tell me when the build is done, please.', 'tell me when the build is done please',
                     'when the build is done, tell me please', 'When the build is done, then tell me, please!'):
            self.assertEqual(order(said), ('build is done', 'tell me'), said)
        w = rig.Page(dict(role='Text', label='Building...'))
        self.assertIsNotNone(prepare(w, 'Tell me when the build is done, please.'))
        for said in ('tell me when the build is done please and send it', 'when the build is done, please send', 'please', 'tell me when please'):
            self.assertIsNone(prepare(w, said), said)

    def test_window_turns_need_no_planner(self):
        for condition, start, end in [('the build finishes', 'Building...', 'Build succeeded'),
                                      ('the chat replies', 'Typing...', 'New message'),
                                      ('the page loads', 'Loading...', 'Page loaded'),
                                      ('the coding agent asks', 'Working...', 'Needs your input')]:
            w = rig.Page(dict(role='Text', label=start))
            p, d = planner(w, lambda _: [dict(do='fail', say='No plan')])
            def change(*a, **k):
                w.rows[1]['label'] = end
            with patch('fresh.wait_for_change', change):
                r = p.run('When ' + condition + ', tell me', w, pilot.LOCAL_TURNS, d)
            self.assertEqual((r['calls'], r['say'].rstrip('.')), (0, end), r)
            self.assertFalse(w.did)

    def test_recheck_cancels_a_replaced_status_before_scrolling(self):
        class Page(rig.Page):
            reads = 0
            def read(self):
                if self.rows[1]['label'] == 'Page loaded':
                    self.reads += 1
                    if self.reads == 2:
                        self.rows[1]['label'] = 'Loading...'
                return self
            def scroll(self, way, at=None):
                self.did.append(way)
        w = Page(dict(role='Text', label='Loading...'))
        p, d = planner(w, lambda _: [dict(do='ask', say='Still loading. Wait?')])
        with patch('fresh.wait_for_change', lambda *a, **kw: w.rows[1].update(label='Page loaded')):
            r = p.run('When the page loads, scroll down', w, pilot.LOCAL_TURNS, d)
        self.assertEqual((r['status'], r['calls'], w.did), ('ask', 1, []))
        self.assertIn('Loading...', p.brain.prompts[0])
        self.assertNotIn('Page loaded', p.brain.prompts[0])

    def test_changed_target_or_wrong_status_drops_the_alert(self):
        for change in (lambda: setattr(w, 'url', 'https://other.invalid'), lambda: w.rows[1].update(label='Build failed')):
            w = rig.Page(dict(role='Text', label='Building...'))
            p, d = planner(w, lambda _: [dict(do='ask', say='Build failed. Show errors?')])
            def finish(*a, **k):
                w.rows[1]['label'] = 'Build succeeded'
                change()
            with patch('fresh.wait_for_change', finish):
                r = p.run('When the build finishes, tell me', w, pilot.LOCAL_TURNS, d)
            self.assertNotIn('Build succeeded', r['say'])
            if w.rows[1]['label'] == 'Build failed':
                self.assertEqual((r['status'], r['calls']), ('ask', 1))
                self.assertIn('Build failed', p.brain.prompts[0])
                self.assertNotIn('Building...', p.brain.prompts[0])
            else:
                self.assertEqual((r['status'], r['calls']), ('stopped', 0))


class LegalMoves(unittest.TestCase):
    def test_castle_through_check_and_discovered_check_en_passant(self):
        from chess_rules import Position, INDEX
        pos = Position('....K..R' + '.'*48 + 'k....r..', rooks=frozenset([7]))
        self.assertNotIn('e1g1', dict(pos.legal()))
        pos = Position('.'*32 + 'K...Pp.r' + '.'*16 + 'k.......', ep=INDEX['f6'])
        self.assertNotIn('e5f6', dict(pos.legal()))

    def test_promotion_and_disambiguation(self):
        from chess_rules import Position
        pos = Position('.N..KN..' + '.'*40 + 'P.......' + '....k...', rooks=frozenset())
        choices = dict(pos.legal())
        self.assertIsNone(pos.resolve('Nd2', choices))
        self.assertEqual(pos.resolve('Nbd2', choices), 'b1d2')
        self.assertEqual(choices[pos.resolve('a8=N', choices)].board[56], 'N')


if __name__ == '__main__':
    unittest.main(verbosity=2)
