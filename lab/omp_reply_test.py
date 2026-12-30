"""Offline OMP receipt checks using synthetic transcripts and a recording mailbox."""
import testpc          # also when run as a file
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from agent_connect.adapters import omp


class ReplyTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.path = Path(scratch.name) / "session.jsonl"
        self.path.touch()
        self.n = 0
        self.ad = omp.OmpAdapter()
        self.card = dict(id="synthetic", pid=12, began=0, changed=0, connection="fixture",
                         state="idle", target="fixture")
        self.conv = {"id": "synthetic", "_pid": 12}
        self.ad._card = lambda c: self.card
        self.ad._path = lambda c: str(self.path)

    def send(self, text="Check the build"):
        with patch.object(omp.mailbox, "hand_over") as hand:
            receipt = self.ad.send(self.conv, text, sender="TerpPilot", note="for the user")
        hand.assert_called_once()
        return receipt, hand.call_args.args[2]["text"]

    def add(self, role, content, **extra):
        self.n += 1
        row = dict(type="message", id=str(self.n), parentId=str(self.n - 1),
                   message=dict(role=role, content=content, **extra))
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")

    def test_concurrent_same_words_reversed_and_similar_next(self):
        first, one = self.send()
        second, two = self.send()
        self.assertNotEqual(first["id"], second["id"])
        self.add("user", two)
        self.add("assistant", "second result")
        self.assertFalse(self.ad.answer(self.conv, first)["seen"])
        self.add("user", one)
        self.add("assistant", [{"type": "text", "text": "Starting checks"},
                               {"type": "toolCall", "name": "shell"}], stopReason="toolUse")
        self.add("toolResult", "internal details")
        self.add("assistant", "first result", stopReason="stop")
        self.add("user", "Check the build again")
        self.add("assistant", "third result")
        self.card["state"] = "working"
        for receipt, text in ((first, "first result"), (second, "second result")):
            self.assertEqual(self.ad.answer(self.conv, receipt), dict(seen=True, done=True, text=text))

    def test_error_then_similar_healthy_request(self):
        failed, first = self.send()
        later, second = self.send("Check the builds")
        self.add("user", first)
        self.add("assistant", "unfinished", stopReason="error", errorMessage="internal detail")
        self.card["state"] = "working"
        self.assertEqual(self.ad.answer(self.conv, failed), dict(seen=True, done=False, text=""))
        self.add("user", second)
        self.add("assistant", "healthy", stopReason="stop")
        with self.assertRaisesRegex(omp.ConnectError, "stopped with an error") as err:
            self.ad.answer(self.conv, failed)
        self.assertNotIn("internal detail", str(err.exception))
        self.card["state"] = "idle"
        self.assertEqual(self.ad.answer(self.conv, later)["text"], "healthy")

    def test_image_only_user_turn_has_its_own_answer(self):
        receipt, text = self.send()
        self.add("user", text)
        self.add("assistant", "build passed", stopReason="stop")
        self.add("user", [{"type": "image", "mimeType": "image/png", "data": "AA=="}])
        self.add("assistant", "details of a different image")
        self.assertEqual(self.ad.answer(self.conv, receipt)["text"], "build passed")

    def test_aborted_partial_text_is_not_a_result(self):
        receipt, text = self.send()
        self.add("user", text)
        self.add("assistant", "all checks passed except", stopReason="aborted")
        self.add("user", "Check the build again")
        self.add("assistant", "healthy", stopReason="stop")
        with self.assertRaisesRegex(omp.ConnectError, "stopped"):
            self.ad.answer(self.conv, receipt)

    def test_interrupted_tool_preface_is_not_a_result(self):
        receipt, text = self.send()
        self.add("user", text)
        self.add("assistant", [{"type": "text", "text": "checking now"},
                               {"type": "toolCall", "name": "shell"}], stopReason="toolUse")
        self.add("toolResult", "output")
        self.card["state"] = "working"
        self.assertFalse(self.ad.answer(self.conv, receipt)["done"])
        self.add("user", "Check the build again")
        self.add("assistant", "healthy", stopReason="stop")
        # Tools alone finish with an empty reply (agent_connect.core.wait_reply).
        self.assertEqual(self.ad.answer(self.conv, receipt), dict(seen=True, done=True, text=""))
        self.assertIn("checking now", [m["text"] for m in self.ad.read(self.conv)])

    def test_tool_only_turn_remains_an_empty_reply(self):
        receipt, text = self.send()
        self.add("user", text)
        self.add("assistant", [{"type": "toolCall", "name": "check"}], stopReason="toolUse")
        self.add("toolResult", "ok")
        self.assertEqual(self.ad.answer(self.conv, receipt), dict(seen=True, done=True, text=""))

    def test_retry_tool_preamble_does_not_clear_failure(self):
        receipt, text = self.send()
        self.add("user", text)
        self.add("assistant", "unfinished", stopReason="error")
        self.add("assistant", [{"type": "text", "text": "checking now"},
                               {"type": "toolCall", "name": "shell"}], stopReason="toolUse")
        self.add("toolResult", "output")
        self.add("user", "Check the build again")
        with self.assertRaisesRegex(omp.ConnectError, "stopped with an error"):
            self.ad.answer(self.conv, receipt)

    def test_retry_with_tool_then_same_turn_healthy(self):
        receipt, text = self.send()
        self.add("user", text)
        self.add("assistant", "unfinished", stopReason="error")
        self.add("assistant", [{"type": "toolCall", "name": "check"}], stopReason="toolUse")
        self.add("toolResult", "ok")
        self.add("assistant", "healthy", stopReason="stop")
        self.assertEqual(self.ad.answer(self.conv, receipt), dict(seen=True, done=True, text="healthy"))


if __name__ == "__main__":
    unittest.main()
