"""Only made-up call files and clocks. No windows, audio, settings or installed accounts."""
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import realproof as proof


class Scorecard(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.calls = Path(folder.name)
        self.start = 1_800_000_000.0
        self.file = self.log(1)
        self.line = '{"at": 1800000003.25, "kind": "end", "why": ""}'

    def log(self, offset):
        return self.calls / time.strftime("%Y-%m-%d_%H%M%S.jsonl", time.localtime(self.start + offset))

    def test_private_payload_cannot_escape(self):
        private = '{"at": 1800000002.5, "kind": "heard", "text": "private@example.invalid"}'
        for unsafe in (private, self.line.replace('""', '"private"'), self.line[:-1] + ', "text": "private"}',
                       self.line + "private", "private " + self.line, self.line.replace("003.25", "000.0")):
            with self.subTest(line=unsafe):
                self.file.write_bytes((unsafe + "\r\n").encode())
                self.assertIsNone(proof.hangup(self.calls, self.start + .5, self.start + 4))
        self.file.write_bytes((private + "\r\n" + self.line + "\r\n").encode())
        self.assertEqual(proof.hangup(self.calls, self.start, self.start + 4), self.line)
        self.assertIsNone(proof.hangup(self.calls, self.start, self.start + 2))
        self.assertIsNone(proof.hangup(self.calls, self.start + 2, self.start + 4))
        self.log(2).write_bytes(b"unfinished")
        self.assertIsNone(proof.hangup(self.calls, self.start, self.start + 4))

    def test_no_old_typed_or_incomplete_calls(self):
        self.log(-1).write_bytes((self.line + "\n").encode())
        (self.calls / (self.file.name[:11] + "typed.jsonl")).write_bytes((self.line + "\n").encode())
        self.assertIsNone(proof.hangup(self.calls, self.start, self.start + 4))
        self.file.write_bytes(self.line.encode())
        self.assertIsNone(proof.hangup(self.calls, self.start, self.start + 4))

    def test_choice_is_not_inferred_from_log_or_carried_to_next_step(self):
        self.file.write_bytes((self.line + "\n").encode())
        with patch.object(time, "monotonic", side_effect=[1, 5, 9, 11, 12]), \
                patch.object(time, "time", side_effect=[self.start, self.start + 4, self.start + 8]):
            session = proof.Session(self.calls)
            session.mark("pass")
            session.mark("wrong")
            session.mark(None)
            session.mark("pass")
        self.assertEqual(session.rows[:3], [("pass", 4, self.line), ("wrong", 4, None), ("skipped", 2, None)])
        self.assertEqual(session.rows[3:], [("skipped", 0, None)] * (len(proof.STEPS) - 3))

    def test_six_minutes_never_starts_mail_without_an_opt_in(self):
        with patch.object(time, "monotonic", return_value=100) as clock:
            session = proof.Session(self.calls)
            clock.return_value = 460
            session.mark("pass")
            self.assertEqual(session.rows, [("skipped", 360, None)] + [("skipped", 0, None)] * 4)
            self.assertTrue(session.offer)
            clock.return_value = 530
            session.proceed()
            self.assertEqual(session.deadline, 890)
            clock.return_value = 890
            session.mark("pass")
            self.assertTrue(session.offer)
            session.proceed()
            self.assertEqual(session.deadline, 1000)
            clock.return_value = 1000
            session.mark("pass")
            self.assertTrue(session.done)
            self.assertTrue(all(r[0] == "skipped" for r in session.rows))

    def test_skip_dependencies_and_decline_last_round(self):
        session = proof.Session(self.calls)
        session.mark("wrong")
        self.assertEqual(session.rows[1], ("skipped", 0, None))  # no obby to fix
        self.assertIn("Play", session.cleanup)
        for _ in range(3):
            session.mark("pass")
        self.assertTrue(session.offer)
        session.proceed()
        for _ in range(3):
            session.mark("skipped")
        self.assertTrue(session.offer)  # no Excel book to report on
        session.mark(None)
        self.assertTrue(session.done)
        self.assertNotIn("pass", [row[0] for row in session.rows[5:]])

    def test_shared_summary_is_only_public_labels_results_and_elapsed_time(self):
        self.file.write_bytes((self.line + "\n").encode())
        with patch.object(time, "time", side_effect=[self.start, self.start + 4]):
            session = proof.Session(self.calls)
            session.mark("pass")
            session.mark(None)
        self.assertEqual(session.rows[0][2], self.line)
        shared = session.summary()
        self.assertIn("1 passed", shared)
        self.assertIn("Roblox", shared)
        self.assertIn("skipped", shared)
        self.assertNotIn("1800000003", shared)
        self.assertNotIn("Pebble", shared)
        self.assertNotIn(str(self.calls), shared)
        self.assertIn("Play", session.cleanup)

    def test_enough_does_not_charge_the_pause_to_the_next_check(self):
        with patch.object(time, "monotonic", return_value=1) as clock:
            session = proof.Session(self.calls)
            for _ in range(5):
                session.mark("pass")
            clock.return_value = 290
            session.mark(None)
            self.assertTrue(session.done)
            self.assertEqual(session.rows[5:], [("skipped", 0, None)] * (len(proof.STEPS) - 5))


if __name__ == "__main__":
    unittest.main()
