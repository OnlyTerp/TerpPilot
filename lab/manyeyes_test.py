"""One ordinary loop, synthetic windows. No network, desktop or model."""
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import injection_test as rig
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
        self.hidden, self.private = set(), set()
        self.desktop = SimpleNamespace(
            windows=lambda **kw: [dict(**w.at, title=w.title, app_name=w.app, minimized=n in self.hidden,
                                      is_on_screen=n not in self.hidden) for n, w in self.w.items()],
            at=lambda x: self.w[x['window_id']], current=lambda: self.w[1], describe=lambda w: '',
            known=self.w.get, rolling=lambda: False, shy=self.private.__contains__, numbers={i:i for i in self.w})

    def job(self, goal, *turns):
        steps = iter(turns)
        self.brain = Script(lambda _: next(steps, [dict(do='answer', say='Ready.')]))
        self.p = pilot.TerpPilot(rig.Driver(self.w[1]), self.brain, lambda *args: False)
        self.result = self.p.run(goal, self.w[1], pilot.LOCAL_TURNS, self.desktop)
        return self.brain.prompts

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
        self.assertIn('Next result', first)
        self.assertNotIn('secret', first)
        self.assertEqual(get.call_count,1)
        self.assertFalse(w.did)

    def test_ordinary_single_step_still_works(self):
        self.job('Search Aster and Beryl for blue.', [rig.into(1, 'blue'), rig.click(2), dict(do='look')])
        self.assertEqual(self.w[1].rows[1]['value'], 'blue')
        self.assertEqual(self.w[1].did, ['click Search'])
        self.assertFalse(self.w[2].did)


if __name__ == '__main__':
    unittest.main()
