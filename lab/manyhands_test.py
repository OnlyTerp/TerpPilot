"""One reply, independent visible switches. Pure; no desktop, network or user input."""
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import manyeyes_test as eyes
import pilot


class Switches(eyes.Window):
    fox = False
    asks = ''
    pending = ''
    before_press = after_press = staticmethod(lambda: None)

    def __init__(self, n, title, label, on):
        super().__init__(n, title)
        self.rows[1].update(role='CheckBox', label=label, selected=on, web=True)
        self.rows[2].update(role='Button', label='Labels', selected=False, web=True)

    def search_state(self):
        return self.pending

    def soft_switch(self, row, check, dispatch):
        self.before_press()
        check()
        dispatch()
        self.did.append(row['label'])
        self.rows[row['id']] = dict(row, selected=not row['selected'])
        self.after_press()


class Hands(unittest.TestCase):
    def setUp(self):
        eyes.FirstLook.setUp(self)
        for n, label in enumerate(('Trails', 'Parking', 'Breakfast'), 1):
            self.w[n] = Switches(n, self.w[n].title, label, n == 2)
        self.a, self.b, self.c = self.w[1], self.w[2], self.w[3]
        self.goal = 'Check Trails in Aster, uncheck Parking in Beryl and turn on Breakfast in Clove.'
        self.steps = [dict(window=n, id=1, on=n != 2) for n in (1, 2, 3)]
        self.cards = []

    def run_job(self, steps=None, approve=None, change=None, **more):
        def plan(text):
            if change:
                change()
            return [dict(do='hands', steps=self.steps if steps is None else steps, **more), dict(do='click', id=2)]
        brain = eyes.Script(plan)
        brain.max_calls = 1
        self.p = pilot.TerpPilot(eyes.rig.Driver(self.a), brain, approve or (lambda *a: False))
        result = self.p.run(self.goal, self.a, pilot.LOCAL_TURNS, self.desktop)
        self.assertEqual(len(brain.prompts), 1, brain.prompts[-1][:600])
        self.prompt = brain.prompts[0]
        return result

    def ask_for(self, *windows):
        risk = pilot.TerpPilot.risk
        def ask(p, step, w, *a, **kw):
            if w in windows:
                return 'Press ' + w.rows[1]['label']
            return risk(p, step, w, *a, **kw)
        self.enterContext(patch.object(pilot.TerpPilot, 'risk', ask))

    def test_one_answer_overlapping_presses_and_grouped_undo(self):
        meet = threading.Barrier(3)
        for w in (self.a, self.b, self.c):
            w.before_press = lambda: meet.wait(1)
        result = self.run_job(self.steps[::-1])
        self.assertIn('"do":"hands"', self.prompt)
        self.assertEqual(result['status'], 'done', result)
        self.assertEqual([w.did for w in self.w.values()], [['Trails'], ['Parking'], ['Breakfast'], []])
        self.assertEqual(len(self.p.past.jobs()[0]), 3)
        for w in (self.a, self.b, self.c):
            w.before_press = lambda: None
        result = self.p.run('Undo that', self.a, pilot.LOCAL_TURNS, self.desktop)
        self.assertEqual(result['status'], 'done', result)
        self.assertEqual([w.rows[1]['selected'] for w in (self.a, self.b, self.c)], [False, True, False])
        self.assertFalse(self.p.past.jobs())

    def test_ordinary_click_reply_cannot_fall_through_in_the_current_window(self):
        brain = eyes.Script(lambda _: [dict(do='click', id=1), dict(do='window', window=2)])
        p = pilot.TerpPilot(eyes.rig.Driver(self.a), brain, lambda *a: False)
        result = p.run(self.goal, self.a, pilot.LOCAL_TURNS, self.desktop)
        self.assertEqual(result['status'], 'fail')
        self.assertFalse(any(w.did for w in self.w.values()))
        self.assertFalse(p.past.done)

    def test_stop_while_waiting_for_a_card_cancels_even_a_late_yes(self):
        self.ask_for(self.b)
        release = threading.Event()
        workers = []
        def approve(*args):
            workers.append(threading.current_thread())
            self.p.halted = True
            release.wait(2)
            return True
        try:
            result = self.run_job(approve=approve)
            self.assertEqual(result['status'], 'stopped')
        finally:
            release.set()
        worker, = workers
        worker.join(1)
        self.assertFalse(worker.is_alive())
        self.assertFalse(self.b.did)

    def test_duplicates_dependencies_new_fields_and_wrong_ids_fail_before_any_press(self):
        for bad in (dict(window=2), dict(window=True), dict(id=True), dict(id=2), dict(on=1),
                    dict(on=False), dict(needs=[2]), dict(do='click'), dict(window=4)):
            with self.subTest(bad=bad):
                result = self.run_job([self.steps[0] | bad, *self.steps[1:]])
                self.assertNotEqual(result['status'], 'done')
                self.assertFalse(any(w.did for w in self.w.values()))
        self.run_job(self.steps[:2])
        self.run_job(approved=True)
        self.assertFalse(any(w.did for w in self.w.values()))

    def test_not_offered_for_indirect_dependent_ambiguous_or_shared_targets(self):
        for goal in ('Read Trails in Aster, Parking in Beryl and Breakfast in Clove.',
                     'Check Trails in Aster then uncheck Parking in Beryl and check Breakfast in Clove.',
                     'Check Trails in Aster if Parking in Beryl is off and check Breakfast in Clove.',
                     'Check Trails in Aster, uncheck Parking in Beryl and check Labels in Aster.'):
            with self.subTest(goal=goal):
                self.goal = goal
                self.run_job()
                self.assertNotIn('"do":"hands"', self.prompt)
        self.goal = 'Check Trails in Aster, uncheck Parking in Beryl and check Breakfast in Clove.'
        self.c.url = self.a.url + 'other'
        self.run_job()
        self.assertNotIn('"do":"hands"', self.prompt)
        self.c.url = 'https://clove.invalid/'
        self.c.rows[2]['label'] = 'Breakfast'
        self.run_job()
        self.assertNotIn('"do":"hands"', self.prompt)
        self.assertFalse(any(w.did for w in self.w.values()))

    def test_ordinary_guard_names_the_window_even_without_an_explicit_model_warning(self):
        self.goal = self.goal.replace('Parking', 'Forwarding')
        self.b.rows[1]['label'] = 'Forwarding'
        def decline(what, chosen):
            self.cards.append(what)
            return False
        result = self.run_job(approve=decline)
        self.assertEqual(len(self.cards), 1, result)
        self.assertIn('turn off forwarding', self.cards[0].lower())
        self.assertIn('Beryl', self.cards[0])
        self.assertEqual([self.a.did, self.b.did, self.c.did], [['Trails'], [], ['Breakfast']])

    def test_named_card_holds_one_only_and_silence_is_no(self):
        self.ask_for(self.b)
        ready = threading.Event()
        self.a.after_press = ready.set
        def approve(what, chosen):
            self.cards.append((what, self.p.card.copy(), ready.wait(1)))
        result = self.run_job(approve=approve)
        self.assertEqual(len(self.cards), 1, result)
        what, card, worked = self.cards[0]
        self.assertIn('Beryl', what)
        self.assertEqual(card['what'], what)
        import app
        self.assertIn('Beryl', app.Session.question(SimpleNamespace(terppilot=self.p), what, '', card))
        self.assertTrue(worked)
        self.assertEqual([self.a.did, self.b.did, self.c.did], [['Trails'], [], ['Breakfast']])
        self.assertNotEqual(result['status'], 'done')
        self.assertIn('Beryl', result['say'])

    def test_two_cards_only_one_yes(self):
        self.ask_for(self.a, self.b)
        def approve(what, chosen):
            self.cards.append(what)
            return 'Beryl' in what
        self.run_job(approve=approve)
        self.assertEqual(len(self.cards), 2)
        self.assertEqual([self.a.did, self.b.did], [[], ['Parking']])

    def test_changed_during_yes_is_left_alone(self):
        self.ask_for(self.b)
        def approve(*args):
            self.b.rows[1]['selected'] = False
            return True
        result = self.run_job(approve=approve)
        self.assertEqual(self.b.did, [])
        self.assertIn('Beryl', result['say'])
        self.assertNotEqual(result['status'], 'done')
        self.assertEqual(len(self.p.past.done), 2)

    def test_changed_after_first_look_or_during_final_check_is_not_pressed(self):
        self.a.before_press = lambda: self.private.add(1)
        self.b.before_press = lambda: setattr(self.b, 'pending', 'dialog')
        result = self.run_job(change=lambda: self.c.rows[1].update(at=(0, 5, 72, 24)))
        self.assertFalse(any(w.did for w in self.w.values()))
        self.assertNotEqual(result['status'], 'done')
        self.assertFalse(self.p.past.done)

    def test_owner_input_since_the_look_only_vetoes_that_window(self):
        touched = set()
        def watch():
            self.p.activity = SimpleNamespace(ready=True, mark=lambda h: (int(h in touched), 0))
        self.b.before_press = lambda: touched.add(self.b.at['window_id'])
        result = self.run_job(change=watch)
        self.assertIn('Beryl', result['say'])
        self.assertEqual([self.a.did, self.b.did, self.c.did], [['Trails'], [], ['Breakfast']])
        self.assertEqual(len(self.p.past.done), 2)

    def test_already_right_is_not_toggled_and_failed_readback_is_not_retried(self):
        self.c.rows[1]['selected'] = True
        self.b.after_press = lambda: setattr(self.b, 'pending', 'dialog')
        result = self.run_job()
        self.assertEqual([self.a.did, self.b.did, self.c.did], [['Trails'], ['Parking'], []])
        self.assertNotEqual(result['status'], 'done')
        self.assertIn('Beryl', result['say'])

    def test_undo_never_hits_the_same_label_in_a_different_tab(self):
        self.run_job()
        self.b.tabs = [dict(id=42, selected=True)]
        self.p.run('Undo that', self.a, pilot.LOCAL_TURNS, self.desktop)
        self.assertEqual(self.b.did, ['Parking'])
        self.assertFalse(self.b.rows[1]['selected'])

    def test_no_mouse_fallback_for_a_covered_switch(self):
        import page
        w = SimpleNamespace(takes_it=lambda *a: False, reach=lambda *a: self.fail('tried to move to the switch'))
        with self.assertRaises(page.Slid):
            page.Page.default(w, dict(label='Trails'), 10, 10, switch=True)

    def test_busy_window_is_not_shared_with_search(self):
        import manysearch
        with manysearch.lease(self.b.at['window_id']):
            result = self.run_job()
        self.assertIn('Beryl', result['say'])
        self.assertEqual([self.a.did, self.b.did, self.c.did], [['Trails'], [], ['Breakfast']])

    def test_live_toggle_must_still_match_the_read_state_and_leave_the_caret_alone(self):
        import page
        el = SimpleNamespace(CurrentIsOffscreen=False, CurrentIsPassword=False, CurrentIsEnabled=True,
                             GetCurrentPropertyValue=lambda key: 1)
        row = dict(at=(0, 0, 20, 20), selected=False, el=el)
        log = []
        w = SimpleNamespace(stir=lambda: None, url='https://aster.invalid/', doc=object(), has_it=lambda: None,
                            default=lambda *a, **kw: lambda: log.append('press'), still_there=lambda: True,
                            as_read=lambda r: True, takes_it=lambda *a: True)
        with patch.object(page, 'address_of', return_value=w.url), patch.object(page, 'box_of', return_value=row['at']):
            with self.assertRaises(page.Stop):
                page.Page.soft_switch(w, row, lambda: None, lambda: log.append('commit'))
            row['selected'] = True
            w.has_it = lambda: SimpleNamespace(CurrentControlType=50004)
            with self.assertRaises(page.Stop):
                page.Page.soft_switch(w, row, lambda: None, lambda: log.append('commit'))
        self.assertFalse(log)

    def test_stop_inside_the_last_check_holds_every_hand(self):
        gate = threading.Barrier(3, action=lambda: setattr(self.p, 'halted', True))
        for w in (self.a, self.b, self.c):
            w.before_press = lambda: gate.wait(1)
        result = self.run_job()
        self.assertEqual(result['status'], 'stopped')
        self.assertFalse(any(w.did for w in self.w.values()))
        self.assertFalse(self.p.past.done)


if __name__ == '__main__':
    unittest.main()
