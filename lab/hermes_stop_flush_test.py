"""Hermes Stop uses a real ACP queue and writer, with an in-memory pipe only."""
import json
import queue
import sys
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from agent_connect.acp import ACP
from agent_connect.adapters.hermes import HermesAdapter, _Chat, _Turn
from agent_connect.core import ConnectError, IDLE


class Pipe:
    def __init__(self):
        self.messages = []
        self.flush = Mock()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass

    def write(self, raw):
        self.messages.append(json.loads(raw))
        return len(raw)


class StopFlush(unittest.TestCase):
    def setUp(self):
        self.pipe = Pipe()
        w = self.wire = ACP.__new__(ACP)
        w._call, w._job, w._closed = None, None, False
        w._p = SimpleNamespace(stdin=self.pipe, kill=Mock(), wait=Mock())
        w._out, w._condition = queue.Queue(maxsize=8), threading.Condition()
        self.addCleanup(w.close)

    def writer(self):
        thread = threading.Thread(target=self.wire._write, daemon=True)
        thread.start()

        def finish():
            self.wire.close()
            thread.join(2)
            self.assertFalse(thread.is_alive())

        self.addCleanup(finish)

    def test_flush_of_previous_message_does_not_confirm_stop(self):
        self.wire.notify("initialized", {})
        self.pipe.flush.side_effect = [None, BrokenPipeError()]
        self.writer()
        with self.assertRaises(ConnectError):
            self.wire.notify("session/cancel", {"sessionId": "ours"})
        self.assertEqual([m["method"] for m in self.pipe.messages], ["initialized", "session/cancel"])
        self.assertEqual(self.pipe.flush.call_count, 2)

    def test_closed_between_enqueue_and_write(self):
        put = self.wire._out.put_nowait

        def close_after_enqueue(item):
            put(item)
            if item is not None:
                self.wire.close()

        with patch.object(self.wire._out, "put_nowait", close_after_enqueue):
            with self.assertRaises(ConnectError):
                self.wire.notify("session/cancel", {"sessionId": "ours"})
        self.assertFalse(self.pipe.messages)

    def test_stalled_writer_has_bounded_wait_and_retires_wire(self):
        with patch.object(self.wire._condition, "wait_for", return_value=False) as wait:
            with self.assertRaises(ConnectError):
                self.wire.notify("session/cancel", {"sessionId": "ours"})
        self.assertTrue(0 < wait.call_args.kwargs["timeout"] <= 1)
        self.assertTrue(self.wire._closed)
        with self.assertRaises(ConnectError):
            self.wire.notify("session/cancel", {"sessionId": "ours"})
        self.assertFalse(self.pipe.messages)

    def test_success_returns_after_own_flush_once(self):
        self.writer()
        self.assertIsNone(self.wire.notify("session/cancel", {"sessionId": "ours"}))
        self.assertEqual(self.pipe.flush.call_count, 1)
        self.assertEqual(self.pipe.messages, [
            dict(jsonrpc="2.0", method="session/cancel", params={"sessionId": "ours"})])

    def test_failed_write_stays_unresolved_and_drops_late_answer(self):
        ad = HermesAdapter()
        c = ad._chats["ours"] = _Chat("ours", "Fixture", "local", "binding", 1)
        receipt = dict(id="turn", text="check fixture", at=1)
        turn = c.turn = _Turn(c.id, receipt, self.wire)
        c.recent.append(turn)
        self.pipe.write = Mock(side_effect=BrokenPipeError())
        self.writer()
        result = []

        def prompt(*args, update, **kwargs):
            try:
                result.append(ad.cancel(c.row()))
            except ConnectError as exc:
                result.append(str(exc))
            update(dict(sessionId=c.id, update=dict(sessionUpdate="agent_message_chunk",
                                                    content=dict(type="text", text="late"))))
            return dict(stopReason="end_turn")

        with patch.object(ad, "_check_workspace"), patch.object(self.wire, "rpc", prompt), \
                patch.object(turn.finished, "wait", return_value=False):
            ad._run(c, turn, "check fixture", None)
        self.assertEqual(len(result), 1)
        self.assertIn("lost contact", str(result[0]))
        self.assertEqual(self.pipe.write.call_count, 1)
        self.assertEqual(c.row()["state"], IDLE)
        self.assertFalse(c.row()["_live_turn"])
        self.assertTrue(turn.finished.is_set())
        self.assertFalse(turn.answer or any(m["role"] == "agent" for m in c.history))
        with self.assertRaises(ConnectError):
            ad.answer(c.row(), receipt)

    def test_number_of_a_kept_chat_is_not_given_again(self):
        class Wire:
            number = 0

            def rpc(self, method, params, **kwargs):
                if method == "session/prompt":
                    return dict(stopReason="end_turn")
                Wire.number += 1
                return dict(sessionId=f"fixture-{Wire.number}")

            def close(self):
                pass

        here = Path(__file__).resolve().parent
        ad = HermesAdapter(home=here, argv=["fixture"], factory=lambda *args, **kwargs: Wire())
        self.addCleanup(ad.close)

        def new(title=None):
            return ad.new("check fixture", title=title, cwd=here)

        first, second = new(), new()
        self.assertEqual([first["title"], second["title"]], ["Chat 1", "Chat 2"])
        ad._chats[second["id"]].updated = 10
        ad.forget(20)                       # only the chat used since then goes
        self.assertEqual([r["title"] for r in ad.list()], ["Chat 2"])
        self.assertEqual(new()["title"], "Chat 3")
        self.assertEqual(new("chat 4")["title"], "chat 4")
        self.assertEqual(new()["title"], "Chat 5")
        titles = [r["title"].casefold() for r in ad.list()]
        self.assertEqual(len(titles), len(set(titles)), titles)


if __name__ == "__main__":
    unittest.main()
