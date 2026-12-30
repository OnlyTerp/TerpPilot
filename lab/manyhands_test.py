"""One reply, independent visible switches. Pure; no desktop, network or user input."""
import json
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

    def test_offered_switches_have_their_own_question_not_the_last_forms_or_next_job(self):
        import brain
        b = brain.OpenBrain.__new__(brain.OpenBrain)
        b.rules = 'Normal steps'
        history = b.talk = [dict(role='system', content=b.rules), dict(role='user', content='earlier job')]
        with self.assertRaises(pilot.Stop):
            with brain.one_plan(b, 'Only the offered switches'):
                self.assertIn('offered switches', b.talk[0]['content'])
                self.assertNotIn('earlier job', str(b.talk))
                b.talk.append(dict(role='user', content='sensitive form'))
                raise pilot.Stop('cancelled')
        self.assertIs(b.talk, history)
        self.assertNotIn('sensitive form', str(b.talk))
        self.assertNotIn('offered switches', str(b.talk))

    def test_fast_planner_does_not_attach_an_earlier_proposal_to_a_bound_plan(self):
        import brain
        sent = []
        strong = SimpleNamespace(ask=lambda text, *_: sent.append(text))
        planner = brain.FastPlanner(strong, '', {})
        planner.previous = 'unrelated private text'
        with brain.one_plan(planner, 'Only these windows'):
            planner.ask('Several forms')
        self.assertEqual(sent, ['Several forms'])
        planner.ask('Next job')
        self.assertEqual(sent[-1], 'Next job')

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

    def test_two_windows_and_the_third_stays_as_it_is(self):
        self.goal = 'Check Trails in Aster and turn on Breakfast in Clove.'
        self.run_job(steps=[dict(window=1, id=1, on=True), dict(window=3, id=1, on=True)])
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


class Form(Switches):
    def __init__(self, n, title):
        super().__init__(n, title, 'Maps', False)
        for i, label in enumerate(('City', 'Topic', 'Send'), 3):
            self.rows[i] = dict(self.rows[2], id=i, role='Edit' if i < 5 else 'Button', label=label,
                                selected=None, at=(0, i * 40, 200, i * 40 + 32))
        self.written = threading.Event()

    def soft_field(self, row, value, check, dispatch):
        check()
        dispatch()
        self.did.append(value)
        self.rows[row['id']] = dict(row, value=value)
        self.written.set()


class Forms(unittest.TestCase):
    def setUp(self):
        eyes.FirstLook.setUp(self)
        self.forms = [Form(n, self.w[n].title) for n in (1, 2, 3)]
        self.goal = '; '.join(f'Fill {w.title}: City = {city}, Topic = Rail, check Maps, check Labels'
                              for w, city in zip(self.forms, ('Oslo', 'Lyon', 'Bern')))
        self.lines, self.cards = [], []
        for n, w in enumerate(self.forms, 1):
            self.w[n] = w
            self.lines.append(json.dumps(dict(form=[n, 3, 4, 1, 2])) + '\n')
        self.a, self.b, self.c = self.forms

    def job(self, after_first=None, answer=lambda _: False, review='{"do":"review","held":[1,2,3]}', sees=False, goal=None, **run):
        self.brain = eyes.Script(None)
        self.brain.sees, self.pictures = sees, []
        def ask(text, on_text, **kw):
            self.brain.prompts.append(text)
            self.pictures.append(kw.get('picture'))
            if len(self.brain.prompts) == 1 or 'Proposed plans' in text:
                on_text(self.lines[0])
                if after_first:
                    after_first()
                on_text(''.join(self.lines[1:]))
                out = ''.join(self.lines)
            else:
                out = review
                on_text(out)
            return dict(final=out, text=out, first=1, total=1)
        self.brain.ask, self.brain.max_calls = ask, 2
        def approve(what, chosen):
            self.cards.append(what)
            return answer(what)
        self.p = pilot.TerpPilot(eyes.rig.Driver(self.a), self.brain, approve)
        return self.p.run(self.goal if goal is None else goal, self.a, pilot.LOCAL_TURNS, self.desktop, **run)

    def test_text_only_forms_keep_the_last_question_per_window(self):
        self.lines = ['{"form":[1,3,4]}\n', '{"form":[2,3]}\n']
        result = self.job(goal='Fill Aster: City = Oslo, Topic = Rail; Fill Beryl: City = Lyon',
                          answer=lambda what: 'Beryl' in what)
        self.assertEqual(result['status'], 'unproven', result)
        self.assertEqual([self.a.did, self.b.did], [['Oslo'], ['Lyon']])
        self.assertEqual(len(self.cards), 2)
        self.assertTrue(any('Aster' in card and 'Topic' in card for card in self.cards))
        self.assertTrue(any('Beryl' in card and 'City' in card for card in self.cards))

    def test_stop_keeps_the_dispatched_edits_and_one_undo(self):
        def interrupt():
            self.assertTrue(self.a.written.wait(1))
            self.p.halted = True
        result = self.job(interrupt)
        self.assertEqual(result['status'], 'stopped')
        self.assertTrue(result['steps'], result)
        self.assertFalse(self.b.did or self.c.did)
        self.p.halted = False
        self.p.run('Undo that', self.a, pilot.LOCAL_TURNS, self.desktop)
        self.assertFalse(self.a.rows[3]['value'] or self.a.rows[4]['value'] or self.a.rows[1]['selected'])

    def test_one_form_with_a_semicolon_is_an_ordinary_job(self):
        for goal in ('Fill the form: City is Oslo; Topic is Rail', 'Fill out this form: City = Oslo; Topic = Rail',
                     'Fill in the city, it is Oslo, and fill in the topic, it is Rail', 'Fill City = Oslo and fill Topic = Rail'):
            self.lines = ['{"do":"ask","say":"Which one?"}\n']
            with self.subTest(goal=goal):
                result = self.job(goal=goal)
                self.assertEqual((result['status'], result['say']), ('ask', 'Which one?'), result)

    def test_spoken_request_is_heard_to_its_end_and_then_bound(self):
        half = self.goal.split('; ')[0]
        for early in ('', half, half + '; ' + self.goal.split('; ')[1], self.goal):
            for w in self.forms:
                w.did.clear()
                for i in (1, 2):
                    w.rows[i] = dict(w.rows[i], selected=False)
                for i in (3, 4):
                    w.rows[i] = dict(w.rows[i], value='')
            heard = []
            def head(known):
                heard.append(known)
                return self.goal, True
            with self.subTest(early=early):
                result = self.job(goal=early, head=head)
                self.assertTrue(heard)
                self.assertEqual([w.did for w in self.forms], [['Oslo', 'Rail', 'Maps'], ['Lyon', 'Rail', 'Maps'], ['Bern', 'Rail', 'Maps']], result)

    def test_starts_in_stream_and_one_yes_only_covers_that_forms_last_choice(self):
        started = []
        result = self.job(lambda: started.append(self.a.written.wait(1)), lambda what: 'Beryl' in what,
                          '{"do":"review","held":[1,3]}')
        self.assertEqual(started, [True], result)
        self.assertEqual([w.did for w in self.forms], [['Oslo', 'Rail', 'Maps'], ['Lyon', 'Rail', 'Maps', 'Labels'],
                                                       ['Bern', 'Rail', 'Maps']])
        self.assertEqual(len(self.cards), 3)
        for w in self.forms:
            self.assertTrue(any(w.title in card and 'Labels' in card for card in self.cards))
        self.assertEqual(len(self.brain.prompts), 1)
        self.assertEqual(result['calls'], 1)
        self.assertEqual(result['status'], 'unproven')
        self.assertEqual(len(self.p.past.jobs()[0]), 10)
        undo = self.p.run('Undo that', self.a, pilot.LOCAL_TURNS, self.desktop)
        self.assertEqual(undo['status'], 'done', undo)
        for w in self.forms:
            self.assertFalse(w.rows[1]['selected'] or w.rows[2]['selected'] or w.rows[3]['value'] or w.rows[4]['value'])

    def test_clean_round_takes_one_answer_and_no_picture_on_text_only(self):
        result = self.job(answer=lambda _: True)
        self.assertEqual(result['status'], 'done', result)
        self.assertEqual(self.pictures, [None])
        self.assertEqual(result['calls'], 1)

    def test_drift_review_omits_both_success_and_declined_windows_and_cannot_press(self):
        result = self.job(lambda: self.b.rows[3].update(value='private edit'), lambda what: 'Aster' in what,
                          '{"do":"click","id":5}')
        self.assertEqual(result['calls'], 2)
        report = self.brain.prompts[1]
        self.assertIn('"window":2', report)
        for text in ('"window":1', '"window":3', 'private edit', 'Aster', 'Clove'):
            self.assertNotIn(text, report)
        self.assertEqual(self.b.did, [])
        self.assertEqual(self.a.did, ['Oslo', 'Rail', 'Maps', 'Labels'])
        self.assertEqual(self.c.did, ['Bern', 'Rail', 'Maps'])
        self.assertEqual(result['status'], 'unproven')

    def test_transient_loading_after_edit_settles_without_replaying_or_asking_the_model(self):
        states = iter(['loading', ''])
        self.a.search_state = lambda: next(states, '') if self.a.did else ''
        result = self.job()
        self.assertEqual(self.a.did, ['Oslo', 'Rail', 'Maps'], result)
        self.assertEqual(result['calls'], 1)

    def test_one_picture_only_of_the_bound_controls_for_all_forms(self):
        import base64
        import cv2
        import numpy as np
        import sight
        import page
        for n, w in enumerate(self.forms, 1):
            w.doc = w.url
            w.still_there = lambda: True
            w.takes_it = lambda *args: True
            for i, row in w.rows.items():
                row['at'] = (10, i * 40, 130, i * 40 + 32)
                row['el'] = SimpleNamespace(CurrentIsPassword=False, CurrentIsOffscreen=False,
                                            rect=row['at'], GetCurrentPropertyValue=lambda key, r=row: r['value'])
        def capture(w):
            pixels = np.full((260, 200, 3), (21, 42, 83), dtype=np.uint8)
            for i in (1, 2, 3, 4):
                pixels[i * 40:i * 40 + 32, 10:130] = (10, 70 * w.at['window_id'], 10)
            return pixels, (0, 0), 1, 1
        with patch.object(sight, 'capture', side_effect=capture), patch.object(page, 'address_of', side_effect=lambda d:d), \
                patch.object(page, 'box_of', side_effect=lambda e:e.rect):
            self.job(sees=True)
        self.assertEqual(len(self.pictures), 1)
        self.assertTrue(self.pictures[0])
        image = cv2.imdecode(np.frombuffer(base64.b64decode(self.pictures[0]), np.uint8), 1)
        for n in (1, 2, 3):
            self.assertTrue(np.all(image == (10, 70 * n, 10), axis=2).any())
        self.assertFalse(np.all(image == (21, 42, 83), axis=2).any())

    def test_round_reads_overlap_and_a_review_is_never_an_action(self):
        meet = threading.Barrier(3)
        def hold(what):
            if len(self.cards) == 3:
                for w in self.forms:
                    w.before = lambda: meet.wait(1)
            return False
        result = self.job(answer=hold, review='{"do":"click","id":5}')
        self.assertEqual(len(self.cards), 3, result)
        self.assertEqual(meet.n_waiting, 0)
        self.assertFalse(meet.broken)
        self.assertTrue(all(w.did[-1] == 'Maps' for w in self.forms))
        self.assertNotEqual(result['status'], 'done')

    def test_changed_value_does_not_get_overwritten_or_sent_to_review(self):
        self.job(lambda: self.b.rows[3].update(value='my own words'))
        self.assertFalse(self.b.did)
        self.assertEqual(self.b.rows[3]['value'], 'my own words')
        self.assertEqual(self.c.did, ['Bern', 'Rail', 'Maps'])
        self.assertNotIn('my own words', self.brain.prompts[1])
        self.assertNotIn('"window":1', self.brain.prompts[1])
        self.assertNotIn('"window":3', self.brain.prompts[1])

    def test_bad_line_cannot_substitute_send_and_partial_tail_cannot_run(self):
        self.lines[1] = self.lines[1].replace('1, 2]', '1, 5]')
        self.lines[2] = self.lines[2].rstrip()[:-1]
        result = self.job()
        self.assertEqual(self.a.did, ['Oslo', 'Rail', 'Maps'], result)
        self.assertFalse(self.b.did or self.c.did)
        self.assertNotEqual(result['status'], 'done')

    def test_stop_during_stream_holds_every_later_step(self):
        stopped = threading.Event()
        def stop():
            self.p.halted = True
            stopped.set()
        self.a.before_press = stop
        result = self.job(lambda: stopped.wait(1))
        self.assertEqual(result['status'], 'stopped')
        self.assertFalse(any('Maps' in w.did for w in self.forms))

    def test_spoken_fields_require_neither_colons_nor_equals_signs(self):
        self.goal = self.goal.replace(':', ',').replace(' = ', ' is ').replace('; Fill', ' and fill')
        result = self.job()
        self.assertEqual(self.a.did, ['Oslo', 'Rail', 'Maps'], result)
        self.assertEqual(self.b.did, ['Lyon', 'Rail', 'Maps'])
        self.assertEqual(self.c.did, ['Bern', 'Rail', 'Maps'])
        self.assertEqual(len(self.cards), 3)

    def test_duplicate_window_record_never_runs_twice_or_unlocks_following_steps(self):
        self.lines.insert(1, self.lines[0])
        result = self.job()
        self.assertEqual(self.a.did, ['Oslo', 'Rail', 'Maps'], result)
        self.assertFalse(self.b.did or self.c.did)
        self.assertEqual(len(self.cards), 1)
        self.assertEqual(len(self.p.past.jobs()[0]), 3)

    def test_new_user_text_in_a_judged_finished_form_is_not_claimed(self):
        def change(what):
            if len(self.cards) == 3:
                self.b.rows[4]['value'] = 'revised'
            return True
        result = self.job(answer=change, review='{"do":"review","held":[]}')
        self.assertNotEqual(result['status'], 'done')
        self.assertIn('Beryl', result['say'])
        self.assertIn('Topic', result['say'])
        self.assertNotIn('revised', self.brain.prompts[1])

    def test_exact_records_only_no_repaired_keys_or_number_coercion(self):
        for bad in ('"1"', '1.0', '[1]', '2,3,4,1,2], "form": [1', 'true'):
            self.lines = ['{"form":[' + bad + ',3,4,1,2]}\n']
            with self.subTest(bad=bad):
                result = self.job()
                self.assertFalse(self.a.did, result)
                self.assertFalse(self.b.did or self.c.did)

    def test_bound_plan_never_forwards_other_windows_or_unrequested_text(self):
        self.b.words = 'See also: personal extra notes'
        self.job()
        prompt = self.brain.prompts[0]
        self.assertIn('City', prompt)
        self.assertIn('Maps', prompt)
        self.assertNotIn('personal extra notes', prompt)
        self.assertNotIn('Dolomite', prompt)

    def test_private_during_capture_discards_every_picture_and_never_drives_that_window(self):
        import sight
        import page
        self.a.still_there = lambda: True
        self.a.doc = self.a.url
        def changed(w):
            self.private.add(1)
            return None, (0, 0), 1, 1
        with patch.object(sight, 'capture', side_effect=changed) as capture, patch.object(page, 'address_of', side_effect=lambda d:d):
            self.job(sees=True)
        self.assertTrue(capture.called)
        self.assertFalse(any(self.pictures))
        self.assertFalse(self.a.did)

    def test_missing_second_title_cannot_become_a_single_window_edit(self):
        self.goal = self.goal.split(';')[0] + '; Fill Absent: City = Nice, Topic = Bus, check Labels'
        self.lines = ['{"do":"set","id":3,"value":"Oslo"}\n']
        result = self.job()
        self.assertFalse(self.a.rows[3]['value'], result)

    def test_page_autofill_cannot_silently_remove_the_last_question(self):
        write = self.a.soft_field
        def autofill(row, value, check, dispatch):
            write(row, value, check, dispatch)
            if row['label'] == 'Topic':
                self.a.rows[2]['selected'] = True
        self.a.soft_field = autofill
        result = self.job()
        self.assertEqual(self.a.did, ['Oslo', 'Rail'], result)
        self.assertTrue(any('Aster' in card and 'Maps' in card for card in self.cards))
        self.assertEqual(result['calls'], 1)

    def test_private_while_waiting_for_planner_discards_the_request(self):
        think = pilot.TerpPilot.think
        def wait(p, prompt, lines):
            self.private.add(1)
            think(p, prompt, lines)
        with patch.object(pilot.TerpPilot, 'think', wait):
            result = self.job()
        self.assertFalse(self.brain.prompts, result)
        self.assertFalse(any(w.did for w in self.forms))

    def test_empty_plan_does_not_request_a_second_plan(self):
        self.lines = ['\n']
        result = self.job()
        self.assertEqual(len(self.brain.prompts), 1, result)
        self.assertFalse(any(w.did for w in self.forms))
        self.assertEqual(result['status'], 'fail')

    def test_already_set_choices_still_ask_for_the_last_actual_edit(self):
        for w in self.forms:
            w.rows[2]['selected'] = True
        self.b.rows[1]['selected'] = True
        result = self.job()
        self.assertEqual(self.a.did, ['Oslo', 'Rail'], result)
        self.assertEqual(self.b.did, ['Lyon'])
        self.assertEqual(self.c.did, ['Bern', 'Rail'])
        self.assertEqual(len(self.cards), 3)
        self.assertTrue(any('Beryl' in card and 'Topic' in card and 'Rail' in card for card in self.cards))

    def test_late_edit_and_read_only_pattern_cannot_be_replaced(self):
        import page
        log = []
        pattern = SimpleNamespace(CurrentValue='mine', CurrentIsReadOnly=False, SetValue=log.append)
        el = SimpleNamespace(CurrentIsOffscreen=False, CurrentIsPassword=False, CurrentIsEnabled=True,
                             GetCurrentPattern=lambda k: SimpleNamespace(QueryInterface=lambda t: pattern))
        row = dict(at=(0, 0, 20, 20), value='', el=el)
        w = SimpleNamespace(stir=lambda: None, url='https://aster.invalid/', doc=object(), has_it=lambda: None,
                            still_there=lambda: True, as_read=lambda r: True, takes_it=lambda *a: True)
        with patch.object(page, 'address_of', return_value=w.url), patch.object(page, 'box_of', return_value=row['at']):
            for read_only in (False, True):
                pattern.CurrentIsReadOnly = read_only
                with self.assertRaises(page.Stop):
                    page.Page.soft_field(w, row, 'Oslo', lambda: None, lambda: log.append('commit'))
                pattern.CurrentValue = ''
        self.assertFalse(log)

    def test_undo_keeps_a_field_the_owner_edited_later(self):
        result = self.job(answer=lambda _: True, review='{"do":"review","held":[]}')
        self.assertEqual(result['status'], 'done', result)
        self.assertEqual(len(self.cards), 3)
        self.b.rows[4]['value'] = 'mine'
        self.p.run('Undo that', self.a, pilot.LOCAL_TURNS, self.desktop)
        self.assertEqual(self.b.rows[4]['value'], 'mine')
        self.assertFalse(self.a.rows[3]['value'] or self.c.rows[4]['value'])

    def test_no_fallback_for_occupied_or_secret_fields_or_unbound_clauses(self):
        self.lines = ['{"do":"set","id":3,"value":"Paris"}\n']
        for change in (dict(value='mine'), dict(value='', is_password=True), dict(is_password=False, label='Home')):
            self.b.rows[4].update(change)
            result = self.job()
            self.assertNotEqual(result['status'], 'done')
            self.assertFalse(self.a.rows[3]['value'])


class Notes(unittest.TestCase):
    job = Forms.job

    def setUp(self):
        eyes.FirstLook.setUp(self)
        self.cards = []
        for n, w in list(self.w.items()):
            row = dict(role='Edit', label='Text Editor', frame=dict(x=0, y=0, w=200, h=120))
            note = eyes.rig.Native(row, title=w.title + '.txt - Notepad', app='notepad.exe', url='', at=w.at)
            note.hands = eyes.rig.Driver(note)
            self.w[n] = note
        self.a, self.b, self.c, self.source = self.w.values()
        self.source.rows[1]['value'] = 'Rail 73'
        self.goal = 'Copy text from Dolomite.txt into Aster.txt, Beryl.txt and Clove.txt'
        self.lines = [json.dumps(dict(form=[n, 1])) + '\n' for n in (1, 2, 3)]
        self.enterContext(patch.object(pilot.native, 'kind', return_value='Notepad'))
        self.enterContext(patch.object(pilot.native, 'title', lambda h: self.w[h].title))
        self.enterContext(patch.object(pilot.native, 'parts', lambda h: [(100+h, 'EDIT', (0, 0, 200, 120))]))
        self.enterContext(patch.object(pilot.knobs, 'text_of', lambda h: self.w[h-100].rows[1]['value']))

    def values(self):
        return [w.rows[1]['value'] for w in self.w.values()]

    def test_copy_bound_source_into_three_and_undo(self):
        result = self.job()
        self.assertEqual(self.values(), ['Rail 73'] * 4, result)
        self.assertNotIn('Rail 73', self.brain.prompts[0])
        self.assertNotIn('Rail 73', str(result['steps']))
        self.b.rows[1]['value'] = 'mine'
        self.p.run('Undo that', self.a, pilot.LOCAL_TURNS, self.desktop)
        self.assertEqual(self.values(), ['', 'mine', '', 'Rail 73'])

    def test_sort_preserves_line_endings_and_grouped_undo(self):
        self.a.rows[1]['value'] = 'Zulu\r\nAlpha\r\n'
        self.b.rows[1]['value'] = 'pear\nOrange'
        before = self.values()
        self.lines = self.lines[:2]
        result = self.job(goal='Sort the lines in Aster.txt and Beryl.txt')
        self.assertEqual(self.values()[:2], ['Alpha\r\nZulu\r\n', 'Orange\npear'], result)
        self.p.run('Undo that', self.a, pilot.LOCAL_TURNS, self.desktop)
        self.assertEqual(self.values(), before)

    def test_one_copy_is_still_an_ordinary_request(self):
        import manyforms
        self.assertIsNone(manyforms.drafts('Copy text from Aster.txt into Beryl.txt'))

    def test_unopened_and_nonclassic_files_stay_with_the_ordinary_planner(self):
        self.lines = ['{"do":"ask","say":"Where should I work?"}\n']
        goal = 'Write Dragon in Aster.txt and write Tower in Beryl.txt'
        for first, second in (('Other', 'More'), ('Code', 'Code'), ('Notepad', 'Code'), ('New', 'New')):
            with self.subTest(first=first, second=second):
                for w, name, app in ((self.a, 'Aster', first), (self.b, 'Beryl', second)):
                    w.title = name + '.txt - ' + app if app in ('Notepad', 'Code', 'New') else app
                    w.app = 'notepad.exe' if app in ('Notepad', 'New') else 'Code.exe'
                with patch.object(pilot.native, 'kind', lambda h: 'Notepad' if h == 1 and first == 'Notepad' else 'Other'):
                    result = self.job(goal=goal)
                self.assertEqual(result['status'], 'ask', result)
                self.assertIn(goal, self.brain.prompts[0])
                self.assertNotIn('Proposed plans:', self.brain.prompts[0])

    def test_native_drafts_keep_the_ordinary_per_window_gate(self):
        risk = pilot.TerpPilot.risk
        def ask(p, step, w, *a, **kw):
            return 'Confirm draft' if w in (self.a, self.b) else risk(p, step, w, *a, **kw)
        with patch.object(pilot.TerpPilot, 'risk', ask):
            result = self.job(answer=lambda question: 'Beryl.txt' in question)
        self.assertEqual(len(self.cards), 2, result)
        self.assertEqual(self.values(), ['', 'Rail 73', 'Rail 73', 'Rail 73'])

    def test_source_now_private_is_not_copied(self):
        self.job(lambda: self.private.add(4))
        self.assertEqual(self.values()[1:3], ['', ''])

    def test_late_source_change_blocks_the_remaining_writes(self):
        def change():
            self.source.rows[1]['value'] = 'late'
        self.job(change)
        self.assertEqual(self.values()[1:3], ['', ''])
        self.assertNotIn('late', str(self.brain.prompts))

    def test_driver_numbers_native_rows_by_key_and_omits_empty_values(self):
        for w in (self.a, self.b):
            row = w.rows.pop(1)
            row['element_index'] = 0
            del row['id'], row['value']
            w.rows[0] = row
            w.describe = lambda w=w: w.title + ' [0] edit "Text Editor"'
        self.lines = ['{"form":[1,0]}\n', '{"form":[2,0]}\n']
        self.enterContext(patch.object(eyes.rig.Native, 'text', 'Text Editor'))
        with patch.object(pilot.knobs, 'text_of', lambda h: self.w[h-100].rows[0].get('value', '')):
            result = self.job(goal='Write Dragon in Aster.txt and write Tower in Beryl.txt')
        self.assertEqual([w.rows[0].get('value') for w in (self.a, self.b)], ['Dragon', 'Tower'], result)

    def test_named_drafts_do_not_cross_windows(self):
        self.lines = self.lines[1::-1]
        result = self.job(goal='Write Oslo in Aster.txt and write Lyon in Beryl.txt')
        self.assertEqual(self.values(), ['Oslo', 'Lyon', '', 'Rail 73'], result)

    def test_duplicate_document_and_occupied_target_do_not_fall_back(self):
        self.c.rows[1]['value'] = 'mine'
        result = self.job()
        self.assertEqual(self.values(), ['', '', 'mine', 'Rail 73'])
        self.assertIn('Notepad', result['say'])
        self.assertIn('empty', result['say'])
        self.c.rows[1]['value'] = ''
        self.c.title = self.b.title
        self.job()
        self.assertEqual(self.values(), ['', '', '', 'Rail 73'])


if __name__ == '__main__':
    unittest.main()
