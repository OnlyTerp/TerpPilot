"""A late error reading a real reply must end the wait without replaying the task."""
import threading
import time
import unittest
from unittest.mock import patch

from agents_test import App, Host, Hub, agents, receipt_for
from agent_connect.adapters import agy, agy_client


class WatchFailure(unittest.TestCase):
    def setUp(self):
        self.host, self.app = Host(), App("omp", [])
        self.enterContext(patch.object(agents.parts, "stays", return_value=True))
        self.a = agents.Agents(self.host, Hub({"omp": self.app}))
        self.addCleanup(self.a.close)
        self.locked = self.enterContext(patch.object(agents.native, "locked", return_value=False))
        self.private = self.enterContext(patch.object(self.a, "veiled", return_value=False))
        self.enterContext(patch.object(self.app, "marker", return_value=1))
        self.reader = self.enterContext(patch.object(self.app, "answer"))
        self.turn = agents.agentlog.Turn(windows=({},))
        self.conv = dict(app="omp", id="chat", title="Studio", status="open")
        self.mine = dict(conv=self.conv, receipt=receipt_for("Check tests"), turn=self.turn, owed=None,
                         later=False, since=time.time(), gone=threading.Event(), team=None)
        self.a.open["omp", "chat", 1] = self.mine
        self.enterContext(patch.object(self.mine["gone"], "wait", side_effect=[False, False, True]))
        self.a.push("sent", self.conv, ok=True, waiting=True)

    def watch(self):
        self.a.stay(self.mine, True, "landed")
        self.assertEqual(self.app.sent, [])
        self.assertNotIn("private-canary", repr((self.host.pushed, self.host.spoken, self.host.logged, self.turn.why)))
        return self.host.pushed[1:]

    def test_unexpected_reader_failure(self):
        self.reader.side_effect = ValueError("private-canary")
        event, = self.watch()
        self.assertEqual((event["do"], event["id"], event["ok"], event["waiting"]), ("sent", "chat", False, False))
        self.assertEqual(event["why"], self.turn.why)
        self.assertTrue(self.turn.why)
        self.assertEqual(len(self.host.spoken), 1)
        self.reader.assert_called_once()

    def test_stop_during_read(self):
        def stopped(*args):
            self.a.stop()
            raise RuntimeError("read failed")
        self.reader.side_effect = stopped
        self.assertEqual(self.watch(), [])
        self.assertFalse(self.host.spoken)

    def test_private_during_read(self):
        def hidden(*args):
            self.private.return_value = True
            raise ValueError("read failed")
        self.reader.side_effect = hidden
        event, = self.watch()
        self.assertEqual((event["do"], event["name"]), ("dropped", ""))
        self.assertFalse(self.host.spoken)

    def test_locked_during_read(self):
        def locked(*args):
            self.locked.return_value = True
            raise ValueError("read failed")
        self.reader.side_effect = locked
        event, = self.watch()
        self.assertEqual((event["do"], event["name"]), ("dropped", ""))
        self.assertFalse(self.host.spoken)

    def test_deferred_error_is_silent_after_stop(self):
        self.reader.side_effect = ValueError("private-canary")
        with patch.object(agents.pc, "news") as news:
            self.watch()
            still = news.call_args.kwargs["still"]
            self.assertTrue(still())
            self.a.stop()
            self.assertFalse(still())

    def test_error_after_reply_does_not_reverse_success(self):
        self.reader.return_value = dict(done=True, text="Two tests passed.")
        with patch.object(self.a, "offer", side_effect=ValueError("private-canary")):
            event, = self.watch()
        self.assertEqual(event["do"], "answer")
        self.assertEqual(self.turn.answer, "Two tests passed.")
        self.assertEqual(self.turn.why, "")

    def test_verified_reply(self):
        self.reader.return_value = dict(done=True, text="Two tests passed.")
        event, = self.watch()
        self.assertEqual((event["do"], event["text"]), ("answer", "Two tests passed."))
        self.assertEqual(self.turn.answer, event["text"])
        self.assertEqual(self.reader.call_count, 2)


class Reopened(unittest.TestCase):
    """Antigravity was restarted after it answered. It gives no status for a chat that has not run since."""

    def setUp(self):
        self.host, self.ad = Host(), agy.AgyAdapter()
        self.summary = dict(annotations=dict(title="Studio"), stepCount=3)
        self.steps = [dict(type="CORTEX_STEP_TYPE_USER_INPUT", userInput=dict(userResponse="Check tests")),
                      dict(type="CORTEX_STEP_TYPE_PLANNER_RESPONSE", plannerResponse=dict(response="Two tests passed."))]
        self.ad._agy = agy_client.Agy(agy_client.Hub(1, 1, "fixture"))
        self.enterContext(patch.object(self.ad._agy, "rpc", self.rpc))
        self.enterContext(patch.object(agents.parts, "stays", return_value=True))
        self.enterContext(patch.object(agents.native, "locked", return_value=False))
        self.a = agents.Agents(self.host, Hub({"agy": self.ad}))
        self.addCleanup(self.a.close)
        self.enterContext(patch.object(self.a, "veiled", return_value=False))

    def rpc(self, method, body=None, timeout=0):
        if method == "GetAllCascadeTrajectories":
            return dict(trajectorySummaries=dict(chat=self.summary))
        self.assertEqual(method, "GetCascadeTrajectorySteps")
        return dict(steps=self.steps[body["stepOffset"]:])

    def watch(self):
        conv, = self.ad.list()
        mine = dict(conv=conv, receipt=receipt_for("Check tests"), turn=agents.agentlog.Turn(windows=({},)), owed=None,
                    later=False, since=time.time(), gone=threading.Event(), team=None)
        with patch.object(mine["gone"], "wait", side_effect=[False, False, False, True]):
            self.a.stay(mine, True, "landed")
        return conv, [e["text"] for e in self.host.pushed if e.get("do") == "answer"]

    def test_the_answer_is_told_after_a_restart(self):
        conv, answers = self.watch()
        self.assertEqual((conv["status"], conv["state"]), ("UNKNOWN", "idle"))
        self.assertFalse(self.ad.busy(conv))
        self.assertEqual(answers, ["Two tests passed."])

    def test_a_running_chat_is_still_waited_for(self):
        for more in (dict(status="CASCADE_RUN_STATUS_RUNNING"), dict(notFullyIdle=True)):
            with self.subTest(more=more):
                self.summary = dict(annotations=dict(title="Studio"), stepCount=3, **more)
                conv, answers = self.watch()
                self.assertTrue(self.ad.busy(conv))
                self.assertEqual(answers, [])


if __name__ == "__main__":
    unittest.main()
