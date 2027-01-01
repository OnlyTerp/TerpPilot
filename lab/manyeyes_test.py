"""One ordinary loop, synthetic windows. No network, desktop or model."""
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import injection_test as rig
import manyeyes
import pilot
from horizon_script import Script


class Window(rig.Page):
    def __init__(self, n, title):
        super().__init__(rig.box('Search'), rig.button('Search'), title=title, text='report ' + str(n),
                         at=dict(window_id=n, pid=n), url=f'https://{title}.invalid/')
        self.reads, self.before = 0, None

    def read(self):
        self.reads += 1
        if self.before:
            self.before()
        return self


class FirstLook(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(pilot.privacy, 'names', pilot.privacy.Names()))
        self.w = {n: Window(n, title) for n, title in enumerate(('Aster', 'Beryl', 'Clove', 'Dolomite'), 1)}
        self.enterContext(patch.object(pilot.native, 'titles', lambda: [(n, w.at['pid'], w.title) for n,w in self.w.items()]))
        self.hidden, self.private = set(), set()
        self.desktop = SimpleNamespace(
            windows=lambda **kw: [dict(**w.at, title=w.title, app_name=w.app, minimized=n in self.hidden,
                                      is_on_screen=n not in self.hidden) for n, w in self.w.items()],
            at=lambda x: self.w[x['window_id']], current=lambda: next(iter(self.w.values()), None),
            describe=lambda w: 'Open windows:\n' + ', '.join(f'{n}: {x.title}' for n,x in self.w.items()),
            known=self.w.get, rolling=lambda: False, shy=self.private.__contains__, numbers={i:i for i in self.w})

    def job(self, goal, *turns, host=None):
        steps = iter(turns)
        self.brain = Script(lambda _: next(steps, [dict(do='answer', say='Ready.')]))
        self.p = pilot.TerpPilot(rig.Driver(self.w[1]), self.brain, lambda *args: False)
        self.p.host = host
        self.result = self.p.run(goal, self.w[1], pilot.LOCAL_TURNS, self.desktop)
        return self.brain.prompts

    def thought(self, needs, scope=None):
        import app
        sent = []
        session = app.Session.__new__(app.Session)
        session.host, session.memory = SimpleNamespace(), SimpleNamespace(general=lambda *_: [])
        session.terppilot, session.desktop = self.p, self.desktop
        session.alone, session.pictures = False, 0
        session.push, session.speak = lambda **kw: None, lambda _: None
        session.draws, session.check_search = lambda _: False, lambda _: None
        brain = SimpleNamespace(runs=dict(use='claude'), ask=lambda text, *a, **kw:
                                sent.append(text) or dict(final='Ready.', search='hits'))
        with patch.object(app.gaming, 'closed', return_value=None), patch.object(app.gaming, 'playing', return_value=False):
            session.thought(brain, self.p.goal, [], needs, scope)
        prompt, = sent
        return prompt

    def test_thinker_gets_the_same_named_windows(self):
        first, = self.job('Vergleiche Aster, Beryl und Clove.', [dict(do='think', needs='window')])
        self.assertEqual(self.result['status'], 'think')
        prompt = self.thought(self.result['needs'])
        for n in (1, 2, 3):
            label = f'Window {n} ("{self.w[n].title}")'
            self.assertIn(label, first)
            self.assertIn(label, prompt)
            self.assertEqual(prompt.count(f'report {n}'), 1)
        self.assertNotIn('report 4', prompt)

    def test_thinker_sees_even_the_first_long_window_but_not_unread_text(self):
        for n, w in self.w.items():
            w.words = f'report {n} ' + 'x' * 6200 + ' unread tail'
        self.job('Compare Aster, Beryl, Clove and Dolomite.', [dict(do='think', needs='nothing')])
        prompt = self.thought('nothing')
        for n in self.w:
            self.assertIn(f'report {n}', prompt)
        self.assertNotIn('unread tail', prompt)

    def test_thinker_rechecks_privacy_including_continuations(self):
        self.w[2].words = 'report 2 ' + 'x' * 6200 + ' private tail'
        self.job('Compare Aster, Beryl and Clove.', [dict(do='look', window=2, offset=6000)],
                 [dict(do='think', needs='window')])
        self.assertIn('private tail', self.thought('window'))
        self.private.update((1, 2))
        prompt = self.thought('window')
        self.assertIn('report 3', prompt)
        self.assertNotIn('private tail', prompt)
        self.assertNotIn('report 1', prompt)
        self.assertNotIn('report 2', prompt)

    def test_thinker_rejects_a_replaced_tab_even_with_the_same_title(self):
        self.w[2].open_tab = lambda: 21
        with patch('page.tabs', return_value=[dict(id=21, selected=True)]) as tabs:
            first, = self.job('Compare Aster and Beryl.', [dict(do='think', needs='nothing')])
            self.assertIn('report 2', first)
            tabs.return_value = [dict(id=22, selected=True)]
            prompt = self.thought('nothing')
        self.assertIn('report 1', prompt)
        self.assertNotIn('report 2', prompt)

    def test_thinker_for_a_single_window_is_unchanged(self):
        self.job('Read Aster.', [dict(do='think', needs='window')])
        prompt = self.thought('window')
        self.assertIn('The window in front of them:', prompt)
        self.assertIn('report 1', prompt)
        self.assertNotIn('report 2', prompt)

    def test_no_window_bundle_for_web_or_restricted_thinker(self):
        self.job('Compare Aster and Beryl.', [dict(do='think', needs='nothing')])
        self.assertNotIn('report ', self.thought('web'))
        scope = SimpleNamespace(omitted=True, for_thinker=lambda: ['allowed'])
        prompt = self.thought('nothing', scope)
        self.assertIn('allowed', prompt)
        self.assertNotIn('report ', prompt)

    def test_mixed_selected_chart_intervals_are_called_out_by_window(self):
        for n, interval in enumerate(('1H', '24H'), 1):
            self.w[n].rows[1].update(role='TabItem', label=interval, selected=True)
        prompt, = self.job('Compare the Aster and Beryl chart changes today.')
        self.assertIn('Window 1: 1H', prompt)
        self.assertIn('Window 2: 24H', prompt)
        self.assertIn('do not rank', prompt)
        self.w[2].rows[1]['label'] = '1H'
        prompt, = self.job('Compare the Aster and Beryl chart changes today.')
        self.assertNotIn('do not rank', prompt)

    def test_one_turn_no_other_windows(self):
        first, = self.job('Compare Beryl, Clove and Dolomite.')
        for n in (2,3,4):
            self.assertIn('report ' + str(n), first)
        self.assertNotIn('report 1', first)
        self.assertFalse(self.w[1].reads)
        self.assertFalse(any(w.did for w in self.w.values()))

    def test_reads_overlap(self):
        gate = threading.Barrier(3)
        def together():
            if not gate.broken:
                gate.wait(1)
        for w in self.w.values():
            w.before = together
        self.job('Compare Aster, Beryl and Clove.')
        self.assertFalse(gate.broken)
        self.assertFalse(self.w[4].reads)

    def test_exclusions(self):
        first, = self.job('Read Aster and Beryl but do not read Clove.')
        self.assertIn('report 2', first)
        self.assertFalse(self.w[3].reads or self.w[4].reads)

    def test_all_requires_explicit_words_and_does_not_override_privacy(self):
        self.hidden.add(3)
        self.private.add(4)
        first, = self.job('Summarize all open windows.')
        self.assertIn('report 2', first)
        self.assertFalse(self.w[3].reads or self.w[4].reads)

    def test_one_window_does_not_get_multi_instructions(self):
        first, = self.job('In Aster, tell me the title and the first line.')
        self.assertNotIn('list rows', first)
        self.assertFalse(any(w.reads for n,w in self.w.items() if n != 1))

    def test_title_in_literal_is_not_a_request(self):
        self.job('In Aster, type "Compare Beryl and Clove".')
        self.assertFalse(self.w[2].reads or self.w[3].reads)

    def test_shared_program_is_not_a_document(self):
        self.w[1].title = 'Aster - Writer'
        self.w[2].title = 'Beryl - Writer'
        self.job('In Writer read Aster and tell me about it.')
        self.assertFalse(self.w[2].reads)

    def shops(self):
        for n, shop in enumerate(('Aster', 'Beryl', 'Clove'), 1):
            w = self.w[n]
            w.title, w.app = 'Paper 500 sheets | ' + shop + ' Office Supplies', 'chrome.exe'
            w.url = 'https://www.' + shop.lower() + '.com/product'
        return self.enterContext(patch('page.address', side_effect=lambda h: self.w[h].url))

    def test_compare_by_shop_instead_of_shared_product_name(self):
        sent = []
        self.shops()
        first, = self.job('Compare paper prices in the Beryl, Aster and Clove windows.',
                          host=SimpleNamespace(push=lambda **m: sent.append(m), quick=lambda *a: None))
        for n in (1, 2, 3):
            self.assertIn(f'report {n}', first)
        self.assertFalse(self.w[4].reads)
        self.assertEqual([m['text'] for m in sent if m['t'] == 'reads'], ['Reading: Beryl, Aster, Clove'])

    def test_compare_available_shops_without_touching_a_minimized_shop(self):
        address = self.shops()
        self.hidden.add(2)
        first, = self.job('Compare the Aster, Beryl and Clove windows.')
        self.assertIn('report 1', first)
        self.assertIn('report 3', first)
        self.assertIn('Window 2: minimized; could not read it', first)
        self.assertFalse(self.w[2].reads)
        self.assertNotIn(2, [args[0] for args, _ in address.call_args_list])

    def test_unavailable_address_does_not_lose_the_other_verified_shops(self):
        self.shops()
        self.w[1].url = ''
        first, = self.job('Compare the Aster, Beryl and Clove windows.')
        self.assertIn('Window 1: could not read it', first)
        self.assertNotIn('report 1', first)
        self.assertIn('report 2', first)
        self.assertIn('report 3', first)

    def test_site_name_alone_does_not_select_a_disguised_or_ambiguous_window(self):
        self.shops()
        self.w[1].url = 'https://www.aster.com.example.org/'
        self.job('Compare the Aster and Beryl windows.')
        self.assertFalse(self.w[2].reads)
        self.w[1].url = 'https://aster.com/'
        self.w[3].title = 'Printer - Aster'
        self.w[3].url = 'https://aster.com/printer'
        self.job('Compare the Aster and Beryl windows.')
        self.assertFalse(self.w[2].reads or self.w[3].reads)

    def test_one_site_or_quoted_or_negated_comparison_never_probes_addresses(self):
        address = self.shops()
        self.job('Check the Aster window for Beryl paper.')
        self.job('Type "Compare the Aster and Beryl windows."')
        self.job('Do not compare the Aster and Beryl windows.')
        address.assert_not_called()
        self.assertFalse(self.w[2].reads or self.w[3].reads)

    def test_site_cannot_change_address_during_read_and_keep_its_report(self):
        self.shops()
        self.w[2].before = lambda: setattr(self.w[2], 'url', 'https://another.org/')
        first, = self.job('Compare the Aster, Beryl and Clove windows.')
        self.assertNotIn('report 2', first)
        self.assertIn('could not read', first)
        self.assertIn('report 3', first)

    def test_inaccessible_automation_provider_does_not_cancel_other_results(self):
        def stale():
            raise pilot.knobs.COMError(-2147220991, 'element unavailable', (None, None, None, 0, None))
        for n in (1, 2):
            with self.subTest(window=n), patch.object(self.w[n], 'before', stale):
                first, = self.job('Compare Aster, Beryl and Clove.')
                self.assertIn('could not read', first)
                self.assertNotIn(f'report {n}', first)
                self.assertIn('report 3', first)

    def test_one_failure_does_not_lose_the_others(self):
        def closed():
            raise pilot.Stop('closed')
        self.w[2].before = closed
        first, = self.job('Compare Aster, Beryl and Clove.')
        self.assertIn('could not read', first.lower())
        self.assertIn('report 3', first)

    def test_stop_during_a_read(self):
        self.w[2].before = lambda: setattr(self.p, 'halted', True)
        self.job('Compare Aster and Beryl.')
        self.assertEqual(self.result['status'], 'stopped')
        self.assertFalse(self.brain.prompts)

    def test_cut_is_visible_and_retrievable(self):
        self.w[2].words = 'x' * 6200 + ' valuable tail'
        p = self.job('Compare Aster and Beryl.', [dict(do='look', window=2, offset=6000)])
        self.assertNotIn('valuable tail', p[0])
        self.assertIn('offset', p[0])
        self.assertIn('valuable tail', p[1])

    def test_page_ahead_does_not_navigate(self):
        w = self.w[2]
        w.url += 'results?q=book'
        for i in (1,2,3,4):
            w.rows[i] = dict(id=i, role='Text' if i == 1 else 'Hyperlink', label=str(i), enabled=True, focused=False,
                             value='' if i == 1 else w.url + f'&page={i}', at=(i*45, 450, i*45+36, 480))
        with patch('sites.once', return_value=(200, 'utf-8', b'<html><body>Next result<script>secret</script></body></html>', '')) as get:
            first, = self.job('Compare the first 2 pages of results in Aster and Beryl.')
        self.assertNotIn('Next result', first)
        self.assertNotIn('secret', first)
        get.assert_not_called()
        self.assertFalse(w.did)

    def test_structure_not_english(self):
        first, = self.job('Aster sowie Beryl')
        self.assertIn('report 2', first)
        self.assertNotIn('report 3', first)

    def test_source_target(self):
        first, = self.job('Copy the total from Aster into Beryl.')
        self.assertIn('report 1', first)
        self.assertIn('report 2', first)

    def test_local_scope(self):
        import manyeyes
        import tongue
        for code, every, excluding, negative in (
            ('en', 'all open windows', 'except', 'not'),
            ('es', 'todas las ventanas abiertas', 'excepto', 'no'),
            ('de', 'alle offenen fenster', 'außer', 'nicht'),
            ('fr', 'toutes les fenêtres ouvertes', 'sauf', 'pas'),
            ('pt', 'todas as janelas abertas', 'exceto', 'não'),
            ('it', 'tutte le finestre aperte', 'tranne', 'non'),
            ('ar', 'كل النوافذ المفتوحة', 'باستثناء', 'لا'),
            ('bg', 'всички отворени прозорци', 'освен', 'не'),
            ('ca', 'totes les finestres obertes', 'excepte', 'no'),
            ('cs', 'všechna otevřená okna', 'kromě', 'ne'),
            ('da', 'alle åbne vinduer', 'undtagen', 'ikke'),
            ('el', 'όλα τα ανοιχτά παράθυρα', 'εκτός από', 'μην'),
            ('fi', 'kaikki avoimet ikkunat', 'paitsi', 'ei'),
            ('he', 'כל החלונות הפתוחים', 'חוץ מ', 'לא'),
            ('hi', 'सभी खुली विंडो', 'को छोड़कर', 'नहीं'),
            ('hr', 'svi otvoreni prozori', 'osim', 'ne'),
            ('hu', 'minden megnyitott ablak', 'kivéve', 'nem'),
            ('id', 'semua jendela yang terbuka', 'kecuali', 'tidak'),
            ('ja', '開いているすべてのウィンドウ', '以外', 'ない'),
            ('ko', '열려 있는 모든 창', '제외', '마세요'),
            ('nl', 'alle open vensters', 'behalve', 'niet'),
            ('no', 'alle åpne vinduer', 'unntatt', 'ikke'),
            ('pl', 'wszystkie otwarte okna', 'oprócz', 'nie'),
            ('ro', 'toate ferestrele deschise', 'cu excepția', 'nu'),
            ('ru', 'все открытые окна', 'кроме', 'не'),
            ('sk', 'všetky otvorené okná', 'okrem', 'nie'),
            ('sv', 'alla öppna fönster', 'utom', 'inte'),
            ('th', 'หน้าต่างที่เปิดอยู่ทั้งหมด', 'ยกเว้น', 'ไม่'),
            ('tr', 'tüm açık pencereler', 'hariç', 'değil'),
            ('uk', 'усі відкриті вікна', 'крім', 'не'),
            ('vi', 'tất cả các cửa sổ đang mở', 'ngoại trừ', 'không'),
            ('zh', '所有打开的窗口', '除了', '不'),
        ):
            with self.subTest(code=code), patch.object(tongue, 'code', code):
                def chosen(goal):
                    result = manyeyes.select(goal, self.desktop)
                    return set(result[0]) if result else set()
                self.assertEqual(chosen(every), {1, 2, 3, 4})
                self.assertEqual(chosen(f'{every}, {excluding} Clove'), {1, 2, 4})
                self.assertEqual(chosen(f'Aster Beryl; Clove {negative}'), {1, 2})
                self.assertEqual(chosen(f'Aster Beryl; {negative} Clove'), {1, 2})
                self.assertNotIn(4, chosen(f'{negative} {every}; Aster Beryl'))

    def ordinary(self, goal):
        brain = Script(lambda _: [dict(do='answer', say='Ready.')])
        current = self.desktop.current()
        p = pilot.TerpPilot(rig.Driver(current), brain, lambda *args: False)
        with patch('manyeyes.select', return_value=None):
            p.run(goal, current, pilot.LOCAL_TURNS, self.desktop)
        first, = brain.prompts
        return first

    def restarted(self, goal, closed=2):
        """Use the ordinary loop's own closure report, not a copy of its wording."""
        original = self.w
        self.w = {**original, closed: Window(closed, {1: 'Aster', 2: 'Beryl'}[closed])}
        def plan(_):
            if closed in self.w:
                self.w.pop(closed)
                return [dict(do='look', wait=True)]
            return [dict(do='answer', say='Ready.')]
        brain = Script(plan)
        current = self.desktop.current()
        p = pilot.TerpPilot(rig.Driver(current), brain, lambda *args: False)
        try:
            with patch('manyeyes.select', return_value=None), patch.object(
                    pilot.horizon.Progress, 'still', side_effect=AssertionError('waited on absent document')):
                p.run(goal, current, pilot.LOCAL_TURNS, self.desktop)
        finally:
            self.w = original
        first, after = brain.prompts
        self.assertIn({1: 'Aster', 2: 'Beryl'}[closed], first.split('Open windows:')[-1])
        report = after.splitlines()[0]
        self.assertIn('Closed since this job began:', report)
        return self.ordinary(goal) + '\n' + report

    def test_closed_before_look_open_list_matches_ordinary(self):
        goal = 'Compare Aster, Beryl and Clove.'
        self.desktop.listed = (), self.desktop.windows(), 0
        self.w.pop(2)
        first, = self.job(goal)
        self.assertEqual(first, self.ordinary(goal))
        self.assertNotIn('report 2', first)

    def test_current_closed_before_selection_uses_new_front(self):
        goal = 'Compare Aster, Beryl and Clove.'
        self.desktop.listed = (), self.desktop.windows(), 0
        old = self.w.pop(1)
        brain = Script(lambda _: [dict(do='answer', say='Ready.')])
        p = pilot.TerpPilot(rig.Driver(self.w[2]), brain, lambda *args: False)
        p.run(goal, old, pilot.LOCAL_TURNS, self.desktop)
        self.assertEqual(brain.prompts, [self.ordinary(goal)])

    def test_closed_during_look_does_not_wait_on_reader(self):
        release, timed_out = threading.Event(), threading.Event()
        def closed():
            self.w.pop(2)
            if not release.wait(1.5):
                timed_out.set()
        self.w[2].before = closed
        try:
            goal = 'Compare Aster, Beryl and Clove.'
            first, = self.job(goal)
            self.assertEqual(first, self.restarted(goal))
            self.assertNotIn('report 2', first)
            self.assertFalse(timed_out.is_set())
        finally:
            release.set()

    def test_closed_after_look_is_not_a_busy_app(self):
        def plan(_):
            if len(self.brain.prompts) == 1:
                self.w.pop(2)
                return [dict(do='look', wait=True)]
            return [dict(do='answer', say='Beryl is closed.')]
        self.brain = Script(plan)
        self.p = pilot.TerpPilot(rig.Driver(self.w[1]), self.brain, lambda *args: False)
        self.desktop.describe = lambda w: 'Open windows:\n' + ', '.join(x.title for x in self.w.values())
        with patch.object(pilot.horizon.Progress, 'still', side_effect=AssertionError('waited on absent document')):
            self.p.run('Compare Aster, Beryl and Clove.', self.w[1], pilot.LOCAL_TURNS, self.desktop)
        first, second = self.brain.prompts
        self.assertIn('report 2', first)
        self.assertEqual(second, self.restarted('Compare Aster, Beryl and Clove.'))
        self.assertIn('Open windows:', second)
        self.assertNotIn('report 2', second)

    def test_closed_while_answering_is_not_reported_open(self):
        def plan(_):
            if len(self.brain.prompts) == 1:
                self.w.pop(2)
                return [dict(do='answer', say='They are all open.')]
            return [dict(do='answer', say='Beryl is closed.')]
        self.brain = Script(plan)
        self.p = pilot.TerpPilot(rig.Driver(self.w[1]), self.brain, lambda *args: False)
        result = self.p.run('Are Aster, Beryl and Clove open?', self.w[1], pilot.LOCAL_TURNS, self.desktop)
        self.assertEqual(result['say'], 'Beryl is closed.')
        self.assertEqual(self.brain.prompts[-1], self.restarted('Are Aster, Beryl and Clove open?'))

    def test_closing_primary_leaves_the_others_readable(self):
        self.w[1].before = lambda: self.w.pop(1)
        goal = 'Compare Aster, Beryl and Clove.'
        first, = self.job(goal)
        self.assertEqual(first, self.restarted(goal, 1))
        self.assertNotIn('report 1', first)
        self.assertIn('report 2', first)

    def test_closed_before_switch_discards_plan_and_conversation(self):
        goal = 'Compare Beryl, Clove and Dolomite.'
        def old_plan(_):
            self.w.pop(2)
            return [dict(do='window', window=2), rig.click(2)]
        old = Script(old_plan)
        fresh = Script(lambda _: [dict(do='answer', say='Beryl is closed.')])
        self.p = pilot.TerpPilot(rig.Driver(self.w[1]), old, lambda *args: False)
        def renew():
            self.p.brain = fresh
            return True
        self.p.renew = renew
        self.desktop.view = lambda *_: self.fail('stale window switch was dispatched')
        result = self.p.run(goal, self.w[1], pilot.LOCAL_TURNS, self.desktop)
        self.assertIn('report 2', old.prompts[0])
        self.assertEqual(fresh.prompts, [self.restarted(goal)])
        self.assertEqual(result['status'], 'answer')
        self.assertEqual(result['calls'], 2)
        self.assertFalse(result['steps'] or result['repairs'])
        self.assertNotIn(2, self.p.looked)
        self.assertFalse(any(n == 2 for n, _, _ in self.p.lately))

    def test_direct_planner_sees_only_rules_and_fresh_request_after_closure(self):
        goal = 'Compare Aster, Beryl and Clove.'
        seen = []
        class Local(pilot.brains.OpenBrain):
            def read(brain, turn):
                seen.append([m['content'] for m in brain.talk])
                if len(seen) == 1:
                    self.w.pop(2)
                    turn.add('{"do":"window","window":2}\n')
                else:
                    turn.add('{"do":"answer","say":"Beryl is closed."}\n')
        brain = Local('fixture', 'Rules.', client=SimpleNamespace(), own=False)
        p = pilot.TerpPilot(rig.Driver(self.w[1]), brain, lambda *args: False)
        p.run(goal, self.w[1], pilot.LOCAL_TURNS, self.desktop)
        self.assertIn('report 2', seen[0][-1])
        self.assertEqual(seen[1], [brain.rules, self.restarted(goal)])
        p.run('What does Aster show?', self.w[1], pilot.LOCAL_TURNS, self.desktop)
        self.assertEqual(seen[2][:2], seen[1])   # ordinary turns keep their history

    def test_closed_at_switch_does_not_poison_ordinary_answer(self):
        goal = 'Compare Aster, Beryl and Clove.'
        def switch(*_):
            self.w.pop(2)
            raise pilot.Stop('there is no window 2')
        self.desktop.view = switch
        _, second = self.job(goal, [dict(do='window', window=2)], [dict(do='answer', say='Beryl is closed.')])
        self.assertEqual(second, self.restarted(goal))
        self.assertEqual(self.result['status'], 'answer')
        self.assertFalse(self.p.stuck or self.result['steps'] or self.result['repairs'])

    def test_closure_after_a_press_never_replays_it(self):
        button = self.w[1].click
        def close_after(row):
            button(row)
            self.w.pop(2)
        self.w[1].click = close_after
        self.job('Compare Aster and Beryl.', [rig.click(2), dict(do='look')])
        self.assertNotIn(2, self.w)
        self.assertEqual(self.w[1].did, ['click Search'])
        self.assertEqual([s['do'] for s in self.result['steps']], ['click'])

    def test_closed_while_preparing_prompt_never_reaches_planner(self):
        goal = 'Compare Aster, Beryl and Clove.'
        describe = self.desktop.describe
        def closing(w):
            old = describe(w)
            self.w.pop(2, None)
            return old
        self.desktop.describe = closing
        first, = self.job(goal)
        self.desktop.describe = describe
        self.assertEqual(first, self.restarted(goal))

    def test_unmentioned_closure_adds_no_report(self):
        self.w[2].before = lambda: self.w.pop(4)
        goal = 'Compare Aster and Beryl.'
        first, = self.job(goal)
        self.assertEqual(first, self.ordinary(goal))

    def test_reopened_document_is_not_reported_closed(self):
        def replaced():
            self.w.pop(2)
            self.w[4].title = 'Beryl'
        self.w[2].before = replaced
        goal = 'Compare Aster and Beryl.'
        first, = self.job(goal)
        self.assertEqual(first, self.ordinary(goal))

    def test_continue_to_second_chunk_then_third(self):
        self.w[2].words = 'x' * 12000 + ' third chunk'
        _, middle, end = self.job('Compare Aster and Beryl.',
                                  [dict(do='look', window=2, offset=6000)],
                                  [dict(do='look', window=2, offset=12000)])
        self.assertNotIn('third chunk', middle)
        self.assertIn('third chunk', end)

    def test_minimized_is_open_but_not_read(self):
        self.hidden.add(2)
        first, = self.job('Compare Aster, Beryl and Clove.')
        self.assertIn('minimized', first)
        self.assertNotIn('report 2', first)
        self.assertNotIn('\"Beryl\"): not open', first)

    def test_renamed_is_not_the_document_we_read(self):
        self.w[2].before = lambda: setattr(self.w[2], 'title', 'Elsewhere')
        first, = self.job('Compare Aster, Beryl and Clove.')
        self.assertIn('title changed', first)
        self.assertNotIn('report 2', first)
        self.assertNotIn('\"Beryl\"): not open', first)

    def test_tab_changed_under_same_title(self):
        w = self.w[2]
        w.tabs = [dict(id=10, selected=True, label='Beryl')]
        w.open_tab = lambda: 10
        with patch('page.tabs', return_value=[dict(id=11, selected=True, label='Beryl')]):
            first, = self.job('Compare Aster, Beryl and Clove.')
        self.assertIn('tab changed', first)
        self.assertNotIn('report 2', first)
        self.assertIn('report 3', first)

    def test_unavailable_is_reported(self):
        self.hidden.add(2)
        first, = self.job('Compare Aster and Beryl.')
        self.assertIn('could not read', first)
        self.assertFalse(self.w[2].reads)
        self.assertNotIn('report 2', first)

    def test_primary_failure(self):
        def closed():
            raise pilot.Stop('closed')
        self.w[1].before = closed
        first, = self.job('Compare Aster and Beryl.')
        self.assertIn('could not read', first)
        self.assertIn('report 2', first)

    def test_one_open_window_does_not_enumerate_again(self):
        self.desktop.numbers = {1: 1}
        with patch.object(self.desktop, 'windows', side_effect=AssertionError('unexpected enumeration')):
            first, = self.job('Tell me about Aster.')
        self.assertIn('report 1', first)

    def test_exclusion_list(self):
        first, = self.job('Read all open windows except Clove, Dolomite.')
        self.assertIn('report 2', first)
        self.assertFalse(self.w[3].reads or self.w[4].reads)

    def test_following_text_not_another_page(self):
        w = self.w[2]
        w.doc = object()
        with patch('across.everything', return_value=['report 2', 'below the viewport']):
            first, = self.job('Aster Beryl')
        self.assertIn('below the viewport', first)

    def test_compact_scripts(self):
        import manyeyes
        import tongue
        for c, goal in [('zh','比较Aster和Beryl。不要看Clove'), ('ja','AsterとBerylを比較。Cloveを読まない')]:
            with self.subTest(code=c), patch.object(tongue, 'code', c):
                self.assertEqual(set(manyeyes.select(goal, self.desktop)[0]), {1, 2})

    def test_what_he_sees_of_it(self):
        def seen(goal):
            sent, looks = [], []
            with patch('crewlook.Glance', lambda push, windows, *how: looks.append(windows) or SimpleNamespace(read=lambda n=None: None)):
                self.job(goal, host=SimpleNamespace(push=lambda **m: sent.append(m), quick=lambda *a: None))
            return sent, looks
        sent, looks = seen('Compare Clove and Aster.')
        self.assertEqual([m['text'] for m in sent if m['t'] == 'reads'], ['Reading: Clove, Aster'])
        self.assertEqual([list(x.values()) for x in looks], [[3, 1]])
        self.w[1].title = 'Aster.txt - Notepad'
        self.assertEqual(seen('Compare Clove and Aster.')[0][0]['text'], 'Reading: Clove, Aster')
        self.assertEqual(seen('Tell me about Aster.'), ([], []))

    def test_shortcuts_are_left_alone_by_our_own_windows_and_by_two_of_one_name(self):
        import reflex
        shown = [(1, 7, 'TerpPilot'), (2, 7, 'TerpPilot'), (3, 8, 'Settings'), (4, 9, 'Settings'), (5, 10, 'TerpPilot'), (6, 11, 'Aster')]
        self.desktop.allowed = lambda pid: pid != 7         # as Desktop.allowed() has it: we are never a target
        with patch.object(pilot.native, 'titles', lambda: shown):
            for said in ('Hey TerpPilot, next tab', 'hey terra pilot scroll down', 'Hey TerpPilot, open settings please', 'open the settings now'):
                self.assertFalse(reflex.several(said, self.desktop), said)
            self.assertTrue(reflex.several('compare Aster with the settings', self.desktop))

    def test_ordinary_single_step_still_works(self):
        self.job('Search Aster and Beryl for blue.', [rig.into(1, 'blue'), rig.click(2), dict(do='look')])
        self.assertEqual(self.w[1].rows[1]['value'], 'blue')
        self.assertEqual(self.w[1].did, ['click Search'])
        self.assertFalse(self.w[2].did)


class ThatOne(unittest.TestCase):
    """"Go to that one" after an answer that names windows, where one name is the start of another."""
    def one(self, said, *titles):
        titles = dict(enumerate(titles or ('Asset Harbor', 'Asset Harbor Sale'), 1))
        desktop = SimpleNamespace(windows=lambda: [dict(window_id=n, title=title) for n, title in titles.items()],
                                  shy=lambda n: False, numbers={n: n for n in titles})
        return manyeyes.that_one('go to that one', said, desktop)

    def test_a_short_name_beside_a_longer_one_is_a_tie(self):
        self.assertIsNone(self.one('Asset Harbor and Asset Harbor Sale are tied.'))

    def test_the_order_of_the_two_names_does_not_matter(self):
        self.assertIsNone(self.one('Asset Harbor Sale and Asset Harbor are tied.'))

    def test_the_longer_name_alone_is_the_longer_window(self):
        self.assertEqual(self.one('Asset Harbor Sale wins.'), (2, 'Asset Harbor Sale'))

    def test_the_short_name_alone_is_the_short_window(self):
        self.assertEqual(self.one('Asset Harbor wins.'), (1, 'Asset Harbor'))

    def test_the_last_sentence_settles_a_tie(self):
        self.assertEqual(self.one('Asset Harbor and Asset Harbor Sale are tied. Asset Harbor wins.'), (1, 'Asset Harbor'))

    def test_two_windows_of_one_name_stay_a_tie(self):
        self.assertIsNone(self.one('Asset Harbor wins.', 'Asset Harbor', 'Asset Harbor'))


if __name__ == '__main__':
    unittest.main()
