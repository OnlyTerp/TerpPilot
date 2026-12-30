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
            session.mark("wrong")
            session.mark("pass")
            session.mark(None)
            session.mark("pass")
        self.assertEqual(session.rows[:3], [("wrong", 4, self.line), ("pass", 4, None), ("skipped", 2, None)])
        self.assertEqual(session.rows[3:], [("skipped", 0, None)] * (len(proof.STEPS) - 3))

    def test_no_late_pass_at_fifteen_minutes(self):
        with patch.object(time, "monotonic", side_effect=[100, 109, 1000]):
            session = proof.Session(self.calls / "missing")
            session.mark("skipped")
            session.mark("pass")
        self.assertEqual(session.rows[:2], [("skipped", 9, None), ("skipped", 891, None)])
        self.assertLessEqual(sum(s[0] for s in proof.STEPS), 900)


if __name__ == "__main__":
    unittest.main()
