"""Search through the ordinary loop. No browser, model, desktop input or network."""
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import manyeyes_test as eyes
import manysearch
import pilot


class Catalog(eyes.Window):
    def __init__(self, n, title):
        super().__init__(n, title)
        for r in self.body:
            r['web'] = True
        self.rows[3] = dict(eyes.rig.text('catalog'), id=3, value='', focused=False)
        self.semantic, self.queries, self.delay = True, [], 0
        self.pending, self.arrived, self.submitted = None, lambda: None, lambda: None
        self.block, self.fox, self.asks = '', False, ''

    def seeks(self, box=None):
        return self.semantic

    def search_state(self):
        return self.block

    def search_step(self, step, row, check):
        check()
        if step['do'] == 'set':
            self.set(row, step['value'])
            self.did.append('fill')
        elif step['do'] == 'click' and row['role'] == 'Edit':
            row['focused'] = True
        else:
            self.did.append(step['do'])
            self.queries.append(self.body[0]['value'])
            self.pending = time.monotonic() + self.delay
            self.submitted()

    def read(self):
        super().read()
        if self.pending and time.monotonic() >= self.pending:
            self.pending = None
            self.words = self.body[-1]['label'] = self.title + ' ' + {'oak':'71, 82', 'pine':'zero matches', '西':'19'}[self.queries[-1]]
            self.arrived()
        return self


class Search(unittest.TestCase):
    def setUp(self):
        eyes.FirstLook.setUp(self)
        self.w.update({i: Catalog(i,w.title) for i,w in self.w.items()})
        self.a, self.b = self.w[1], self.w[2]
        self.goal = 'Search Aster and Beryl for oak, pine and 西.'

    job = eyes.FirstLook.job

    def search(self, queries='oak', windows=(1,2)):
        return self.job(self.goal, [dict(do='search', windows=list(windows), queries=queries)])

    def shops(self):
        self.a.title = 'Harbor Shop'
        self.a.tabs = [dict(id=20, role='TabItem', label=self.a.title, selected=True)]
        self.a.rows[1]['label'] = 'Search Harbor Shop'
        self.b.title = 'North Books.txt - Writer'
        self.w[3].title = 'City Library - Edge'
        self.desktop.has = lambda _: False
        self.desktop.elsewhere = lambda *a: None

    def test_sentence_from_release_notes(self):
        self.shops()
        for goal in ('Compare the prices in these three shops.',
                     'Search North Books and City Library for Atlas and tell me what each found.'):
            with self.subTest(goal=goal):
                first, = self.job(goal)
                self.assertIn(goal, first)
                self.assertFalse(self.a.did)
                if 'Atlas' in goal:
                    piece = pilot.tongue.parts(goal)[0]
                    self.assertIsNone(pilot.reflex.find(piece, self.a, desktop=self.desktop))
                    self.assertIn('"do":"search"', first)
                    for title in (self.b.title, self.w[3].title):
                        self.assertIn(title, first)

    def test_sentence_never_searches_the_wrong_shop(self):
        self.shops()
        for goal in ('Search north books for atlas', 'Search for Atlas in North Books',
                     'Search both shops for Atlas', 'Search these three shops for Atlas',
                     'Search for Atlas in all three shops', 'Look for Atlas in both windows',
                     'Search all three sites for Atlas', 'Search both tabs for Atlas',
                     'Search for Atlas on those pages', 'Search for Atlas in North Books and City Library',
                     'Search "North Books" for Atlas', 'Search for Atlas in "City Library"'):
            with self.subTest(goal=goal):
                self.assertIsNone(pilot.reflex.find(goal, self.a, desktop=self.desktop))
        with patch.object(pilot.native, 'titles', side_effect=AssertionError('simple search needs no inventory')):
            self.assertEqual(pilot.reflex.find('Search for Atlas', self.a, desktop=self.desktop).value[1], 'atlas')
        literal = pilot.reflex.find('Search for "North Books and City Library"', self.a, desktop=self.desktop)
        self.assertEqual(literal.value[1], 'North Books and City Library')

    def test_sentence_local_search_places(self):
        self.shops()
        scopes = dict(es='ambas tiendas', de='beiden Fenstern', fr='ces trois sites', pt='as duas lojas',
                      it='entrambe le schede', ar='المتجرين', bg='двата магазина', ca='les dues pestanyes',
                      cs='obou oknech', da='begge butikker', el='όλες τις σελίδες', fi='molemmista kaupoista',
                      he='בשתי החנויות', hi='दोनों दुकानों', hr='obje trgovine', hu='mindkét boltban',
                      id='kedua toko', ja='両方の店', ko='두 창에서', nl='beide winkels', no='begge vinduene',
                      pl='obu sklepach', ro='ambele magazine', ru='обоих окнах', sk='oboch obchodoch',
                      sv='båda flikarna', th='ร้านค้าทั้งสอง', tr='iki mağazada', uk='обох магазинах',
                      vi='cả hai cửa hàng', zh='两个商店')
        for code, scope in scopes.items():
            with self.subTest(code=code), patch.object(pilot.tongue, 'code', code):
                # The command is translated; the topic and its place are not.
                goal = 'search for Atlas ' + scope
                self.assertIsNone(pilot.reflex.find(goal, self.a, desktop=self.desktop))

    def test_sentence_yields_before_the_first_piece(self):
        self.shops()
        self.desktop.has = lambda _: True
        for goal in ('Open North Books and open City Library', 'Copy North Books and City Library',
                     'What does North Books say about City Library?', 'Read North Books and City Library',
                     'Compare North Books with City Library'):
            with self.subTest(goal=goal):
                self.assertIsNone(pilot.reflex.find(goal, self.a, desktop=self.desktop))
                self.assertIn(goal, self.job(goal)[0])
                self.assertFalse(self.a.did)

    def test_request_order_uses_whole_window_names(self):
        self.a.title = 'Arch'
        self.goal = 'Search Beryl and Arch for oak.'
        _, result = self.search()
        self.assertLess(result.index('Beryl 71, 82'), result.index('Arch 71, 82'))

    def test_two_matches_and_none_rebuilt_and_slow(self):
        self.a.delay = .21
        def rebuild():
            self.b.rows = {i+4: dict(r, id=i+4) for i,r in self.b.rows.items()}
        self.b.arrived = rebuild
        first, second = self.search(['oak','pine','西'])
        self.assertIn('"do":"search"', first)
        for w in (self.a,self.b):
            self.assertEqual(w.queries, ['oak','pine','西'])
            for result in ('71, 82','zero matches','19'):
                self.assertIn(w.title+' '+result, second)
        self.assertFalse(self.w[3].did)

    def test_one_window_fails_mid_list(self):
        self.b.arrived = lambda: setattr(self.b, 'block', 'dialog')
        _, result = self.search(['oak','pine'])
        self.assertEqual(self.b.queries, ['oak'])
        self.assertEqual(self.a.queries, ['oak','pine'])
        self.assertIn('Aster zero matches', result)
        self.assertIn('dialog', result)

    def test_overlap(self):
        gate = threading.Barrier(2)
        self.a.submitted = self.b.submitted = lambda: gate.wait(1)
        _, result = self.search()
        self.assertIn('Beryl 71, 82', result)
        self.assertIn('Aster 71, 82', result)

    def test_enter_only_and_same_value(self):
        del self.a.rows[2]
        self.a.rows[1].update(label='名前', value='oak')
        self.b.rows[1]['value'] = 'oak'
        self.search()
        self.assertEqual(self.a.did, ['key'])
        self.assertEqual(self.b.did, ['click'])

    def forbid(self, text):
        kinds, wants, _ = pilot.words.forbids(text)
        self.p.bars.forbid(kinds, wants, text, time.perf_counter())

    def test_dont_submit_at_the_last_check_stops_button_and_enter(self):
        del self.a.rows[2]
        gate = threading.Barrier(2, action=lambda: self.forbid("Don't submit it."))
        for w in (self.a, self.b):
            def press(step, row, check, apply=w.search_step):
                if step['do'] == 'key' or row['role'] == 'Button':
                    gate.wait(1)
                apply(step, row, check)
            w.search_step = press
        _, prompt = self.search(['oak', 'pine'])
        self.assertFalse(self.a.queries or self.b.queries)
        self.assertIn("Don't submit it.", prompt)
        self.assertEqual(self.result['status'], 'answer')

    def test_dont_send_during_arrival_keeps_results_but_stops_the_list(self):
        gate = threading.Barrier(2, action=lambda: self.forbid("Don't send it."))
        self.a.submitted = self.b.submitted = lambda: gate.wait(1)
        _, prompt = self.search(['oak', 'pine'])
        for w in (self.a, self.b):
            self.assertEqual(w.queries, ['oak'])
            self.assertIn(w.title + ' 71, 82', prompt)
        self.assertIn("Don't send it.", prompt)

    def test_dont_delete_is_not_dont_submit(self):
        self.a.submitted = lambda: self.forbid("Don't delete it.")
        self.search(['oak', 'pine'])
        for w in (self.a, self.b):
            self.assertEqual(w.queries, ['oak', 'pine'])

    def test_content_cannot_supply_terms_or_windows(self):
        self.a.words = 'secret phrase'
        self.search('secret phrase')
        self.search('oak', (1,3))
        self.search('oak\n')
        self.search('oak', (1,1))
        self.assertFalse(any(w.did for w in self.w.values()))

    def test_no_offer_on_ambiguous_or_personal_form(self):
        self.a.rows[4] = dict(self.a.rows[1], id=4)
        self.b.rows[2]['label'] = 'Send money'
        (first,) = self.job(self.goal)
        self.assertNotIn('"do":"search"', first)
        self.search()
        self.assertFalse(self.a.did or self.b.did)

    def test_all_open_does_not_authorize_a_duplicate_title(self):
        self.b.title = self.a.title
        self.goal = 'Read all open windows. Search Aster for oak.'
        first, *_ = self.search()
        self.assertNotIn('"do":"search"', first)
        self.assertFalse(any(w.did for w in self.w.values()))

    def test_approval_gate_stops_one_window_only(self):
        risk = pilot.TerpPilot.risk
        def gate(p, step, w, *a, **k):
            if w is self.b and step['do'] == 'set':
                return 'Ask first'
            return risk(p, step, w, *a, **k)
        with patch.object(pilot.TerpPilot, 'risk', gate):
            self.search()
        self.assertFalse(self.b.did)
        self.assertEqual(self.a.queries, ['oak'])
        self.assertEqual(self.p.approval_count, 0)

    def test_ordinary_last_moment_gate_can_block_search(self):
        class StaleCatalog(Catalog, pilot.Fresh):
            canvas = None
            def sleeping(self, hwnd):
                return False
        self.b = self.w[2] = StaleCatalog(2, 'Beryl')
        watcher = SimpleNamespace(ready=True, mark=lambda n: (0,0))
        from contextlib import nullcontext
        with patch.object(pilot.activity, 'Watch', return_value=nullcontext(watcher)), \
                patch.object(pilot.native, 'button_scope', side_effect=[(1, 1), (1, 2)]):
            _, result = self.search()
        self.assertFalse(self.b.did)
        self.assertIn('Aster 71, 82', result)
        self.assertIn('window or its dialog changed', result)

    def test_stop_during_slow_result(self):
        def stop():
            self.when = time.perf_counter()
            self.p.halted = True
        self.a.delay = self.b.delay = 2
        self.a.submitted = stop
        self.search(['oak','pine'])
        self.assertEqual(self.result['status'], 'stopped')
        self.assertLess(time.perf_counter()-self.when, .05)
        self.assertEqual(self.a.queries, ['oak'])
        self.assertNotIn('pine', self.b.queries)

    def test_silent_submit_does_not_start_next_query(self):
        self.a.delay = 30
        with patch.object(manysearch, 'TIMEOUT', .4):
            _, result = self.search(['oak','pine'])
        self.assertEqual(self.a.queries, ['oak'])
        self.assertIn('Arrival not confirmed', result)
        self.assertIn('Beryl zero matches', result)

    def test_changed_form_or_tab_stops_list(self):
        self.a.arrived = lambda: self.a.rows[1].update(label='Billing')
        self.b.arrived = lambda: setattr(self.b, 'tabs', [dict(id=8, selected=True)])
        _, result = self.search(['oak','pine'])
        self.assertEqual(self.a.queries, ['oak'])
        self.assertEqual(self.b.queries, ['oak'])
        self.assertIn('Search form changed', result)
        self.assertIn('Page changed', result)

    def test_window_in_use(self):
        with manysearch.lease(2):
            _, result = self.search()
        self.assertFalse(self.b.did)
        self.assertIn('Window in use', result)
        self.assertIn('Aster 71, 82', result)

    def test_hold_cannot_hide_a_new_value(self):
        apply = self.a.search_step
        def takeover(step, row, check):
            if step['do'] == 'click':
                self.a.rows[1]['value'] = 'new value'
            apply(step, row, check)
        self.a.search_step = takeover
        _, result = self.search()
        self.assertFalse(self.a.queries)
        self.assertIn('Search text changed', result)
        self.assertIn('Beryl 71, 82', result)

    def test_private_before_return(self):
        self.b.arrived = lambda: self.private.add(2)
        _, result = self.search()
        self.assertNotIn('Beryl 71, 82', result)
        self.assertIn('Aster 71, 82', result)

    def test_same_browser_does_not_split_aim_from_enter(self):
        self.b.at['pid'] = self.a.at['pid']
        actions = []
        for window in (self.a, self.b):
            del window.rows[2]
            window.rows[1]['value'] = 'oak'
            def act(step, row, check, w=window, apply=window.search_step):
                actions.append((w.title, step['do']))
                if step['do'] == 'click':
                    time.sleep(.04)
                apply(step, row, check)
            window.search_step = act
        self.search()
        self.assertEqual([do for _,do in actions], ['click','key','click','key'])
        self.assertEqual(actions[0][0], actions[1][0])
        self.assertNotEqual(actions[0][0], actions[2][0])

    def test_only_one_step_until_results(self):
        _, result = self.job(self.goal, [dict(do='search', windows=[1,2], queries=['oak']),
                                         dict(do='set', id=1, value='pine')])
        self.assertIn('Beryl 71, 82', result)
        self.assertEqual(self.a.rows[1]['value'], 'oak')

    def test_activity_during_list_is_not_overwritten(self):
        marks = {}
        def take():
            self.p.activity = SimpleNamespace(ready=True, mark=lambda n: marks.get(n, (0,0)))
            marks[1] = (1,time.perf_counter())
            self.a.body[0]['value'] = 'his typing'
        self.a.arrived = take
        self.search(['oak','pine'])
        self.assertEqual(self.a.body[0]['value'], 'his typing')
        self.assertEqual(self.b.queries,['oak','pine'])

    def test_headlines_atom_keeps_first_alternate_link(self):
        import sys
        from datetime import datetime, timezone
        from pathlib import Path
        addons_dir = str(Path(__file__).resolve().parents[1] / "addons")
        if addons_dir not in sys.path:
            sys.path.insert(0, addons_dir)
        from headlines import feeds
        atom = (
            '<feed xmlns="http://www.w3.org/2005/Atom"><entry>'
            '<title>Main story</title>'
            '<link rel="enclosure" href="https://www.npr.org/pic.jpg"/>'
            '<link rel="alternate" type="text/html" href="https://www.npr.org/story"/>'
            '<link rel="alternate" type="application/json" href="https://other.example/story.json"/>'
            '</entry></feed>'
        )
        items = feeds.read(atom, "NPR", datetime(2026, 12, 24, 15, 0, tzinfo=timezone.utc))
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].link, "https://www.npr.org/story")


if __name__ == '__main__':
    unittest.main()
