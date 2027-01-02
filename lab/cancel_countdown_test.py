"""A follow-up about the just-set countdown is not a Stop for a running task."""
import json
import tempfile
import unittest
from pathlib import Path

import horizon_test as rig


class CancelCountdown(unittest.TestCase):
    begin, until = rig.Calls.begin, rig.Calls.until

    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(tmp) / 'timers.json'
        s = self.s = self.begin(rig.Stage(), lambda prompt: self.fail(prompt))
        s.state = 'idle'
        s.host.terppilot = s.terppilot
        s.terppilot.services['timer'] = s.timer
        s.timers = rig.app.pc.Timers(self.path, lambda *a: self.fail('rang'))
        self.addCleanup(s.timers.close)
        self.old = s.timers.add(120, 'tea')
        s.written('Set a timer for twenty seconds')
        self.assertEqual(len(s.timers.list), 2, s.records)

    def test_cancel_that_removes_only_the_new_countdown(self):
        s = self.s
        s.written('cancel that')
        self.until(s, lambda: len(s.timers.list) == 1 or any(m.get('text') == 'Nothing is running' for m in s.pushed))
        self.assertEqual(s.timers.list, [self.old], s.pushed)
        def kept():                             # the list is shorter a moment before the file is
            try:
                return json.loads(self.path.read_text('utf-8'))
            except OSError:
                return None
        self.until(s, lambda: kept() == [self.old])
        self.assertEqual(kept(), [self.old])
        self.assertFalse(s.terppilot.brain.prompts)

    def test_stop_does_not_cancel_a_timer(self):
        self.s.written('stop')
        self.assertEqual(len(self.s.timers.list), 2)
        self.assertNotIn('Nothing is running', [m.get('text') for m in self.s.pushed])

    def test_only_the_latest_of_two_set_in_succession_is_cancelled(self):
        self.s.written('Set a timer for thirty seconds')
        self.s.written('cancel that')
        self.until(self.s, lambda: len(self.s.timers.list) == 2 or any(m.get('text') == 'Nothing is running' for m in self.s.pushed))
        self.assertEqual([t['long'] for t in self.s.timers.list], [120, 20])

    def test_agentdesk_choice_matches_dotted_session_titles(self):
        import time
        from types import SimpleNamespace
        import agentdesk
        owner = SimpleNamespace(turn=1, team_choice=(time.monotonic() + 60, [], 'open', ''), lately=lambda **k: None)
        req = agentdesk.match(owner, 'the next js ui one', 'The Next.js UI one.')
        self.assertIsNotNone(req)
        self.assertEqual((req.kind, req.name), ('choice', 'next.js ui'))


if __name__ == '__main__':
    unittest.main()
