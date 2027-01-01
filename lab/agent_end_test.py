"""Synthetic late answers on the real agent polling and pc.news path. No actual agent or audio."""
import json
import os
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from here import ROOT
import sys
sys.path.insert(0, ROOT)
import agents
import pc
from agents_test import App, Host, Hub, NotOpen, receipt_for
from agent_connect.adapters import claude


class LateAnswer(unittest.TestCase):
    def setUp(self):
        self.host = Host()
        self.host.live = True
        self.ad = App("omp", [])
        self.conv = dict(app="omp", id="demo", title="Build", status="open")
        with patch.object(agents.parts, "stays", return_value=True):
            self.a = agents.Agents(self.host, Hub({"omp": self.ad}))
        self.addCleanup(self.a.close)
        self.enterContext(patch.object(agents.native, "locked", return_value=False))
        self.enterContext(patch.object(self.a, "veiled", return_value=False))
        self.assertEqual(agents.pc.news, pc.news)

    def issue(self, action, point, text="Seven tests passed."):
        class Tick(threading.Event):
            ticks = 0
            def wait(self, timeout=None):
                self.ticks += 1
                return self.is_set() or self.ticks > 10
        # Run wait_for's worker synchronously and skip real polling intervals.
        sync = SimpleNamespace(Event=Tick, Thread=lambda target, **_: SimpleNamespace(start=target))
        hits = []
        def at(where):
            if point == where and not hits:
                hits.append(where)
                action()
        def end(*args, **kwargs):
            at("end")
            turn.over = 1
        turn = SimpleNamespace(end=end, over=None, answer="")
        def push(**event):
            self.host.pushed.append(event)
            if event.get("do") == "answer":
                at("push")
        def held(*_, **__):
            at("gate")
            return None
        self.ad.read = lambda *_a, **_kw: [dict(role="inbox", text="Check build"), dict(role="agent", text=text)]
        self.ad.busy = lambda _conv: False
        with patch.object(agents, "threading", sync), patch.object(self.host, "push", push), patch.object(pc, "held", held):
            self.a.follow(self.conv, receipt_for("Check build"), True, "landed", turn=turn)
        self.assertEqual(hits, [point], self.host.logged)
        self.assertFalse(self.a.open)
        self.assertFalse([e for e in self.host.logged if e.get("kind") == "note"], self.host.logged)

    def test_shared_answer_is_published_once_during_overlapping_polls(self):
        entered, release = threading.Event(), threading.Event()
        original_log = self.host.log

        def log(kind, **fields):
            if threading.current_thread().name == "first-answer" and fields.get("act") == "answer":
                entered.set()
                if not release.wait(3):
                    raise AssertionError("second answer never completed")
            original_log(kind, **fields)

        def waiting():
            return dict(conv=self.conv, gone=threading.Event(), since=agents.time.time() - 1,
                        team=None, turn=SimpleNamespace(end=lambda *a: None))

        first, second = waiting(), waiting()
        self.a.open[("omp", "demo", 1)] = first
        self.a.open[("omp", "demo", 2)] = second
        with patch.object(self.host, "log", log):
            worker = threading.Thread(target=self.a.answered, args=(first, "Seven tests passed."),
                                      name="first-answer")
            worker.start()
            try:
                self.assertTrue(entered.wait(3))
                self.a.answered(second, "Seven tests passed.")
            finally:
                release.set()
                worker.join(3)
                self.a.open.clear()
        self.assertFalse(worker.is_alive())
        self.assertEqual(self.host.spoken, ["OMP in Build says: Seven tests passed."])
        self.assertEqual(sum(e.get("do") == "answer" for e in self.host.pushed), 1)

    def test_plain_stop_keeps_background_wait(self):
        self.issue(self.a.letgo, "end")
        self.assertEqual(self.host.spoken, ["OMP in Build says: Seven tests passed."])

    def test_hangup_keeps_answer_unheard(self):
        self.issue(lambda: setattr(self.host, "live", False), "end")
        self.assertFalse(self.host.spoken)
        self.assertFalse(self.a.answers["omp", "demo"]["heard"])

    def test_all_stop_before_terminal_event(self):
        self.issue(self.a.stop, "end")
        self.assertFalse(self.host.spoken)
        self.assertFalse(self.host.pushed or self.a.answers)

    def test_all_stop_inside_terminal_event(self):
        self.issue(self.a.stop, "push")
        self.assertFalse(self.host.spoken)
        self.assertFalse(self.a.answers)

    def test_all_stop_while_checking_meeting(self):
        self.issue(self.a.stop, "gate")
        self.assertFalse(self.host.spoken)

    def test_hangup_while_checking_meeting(self):
        self.issue(lambda: setattr(self.host, "live", False), "gate")
        self.assertFalse(self.host.spoken)
        self.assertFalse(self.a.answers["omp", "demo"]["heard"])

    def test_all_stop_before_empty_answer(self):
        self.issue(self.a.stop, "end", "")
        self.assertFalse(self.host.spoken or self.host.pushed)


class EndedHard(unittest.TestCase):
    """Claude Code was killed in the middle of its work. What it wrote about itself stays there and says busy."""

    def setUp(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, CLAUDE_CONFIG_DIR=str(home), CLAUDE_DESKTOP_SESSIONS=str(home / "desktop")))
        self.gone = subprocess.Popen([sys.executable, "-c", ""])          # kept, so that Windows gives its number to nobody else
        self.gone.wait()
        self.file = home / "sessions" / f"{self.gone.pid}.json"
        self.file.parent.mkdir()
        self.status("busy")
        chat = home / "projects" / "C--work" / "s1.jsonl"
        chat.parent.mkdir(parents=True)
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        chat.write_text("".join(json.dumps(dict(type=role, timestamp=now, message=dict(content=[dict(type="text", text=text)]))) + "\n"
                                for role, text in (("user", "Check build"), ("assistant", "I look at it."))), "utf-8")
        self.ad, self.receipt = claude.ClaudeAdapter(), receipt_for("Check build")
        self.conv = dict(app="claude", id="s1", title="Build", status="busy", _pid=self.gone.pid, _regfile=str(self.file))

    def status(self, status):
        self.file.write_text(json.dumps(dict(sessionId="s1", cwd="C:\\work", status=status)), "utf-8")

    def test_a_dead_session_is_closed_and_not_busy_for_ever(self):
        self.assertEqual(self.ad.list(), [])
        for ask in (lambda: self.ad.busy(self.conv), lambda: self.ad.answer(self.conv, self.receipt)):
            with self.assertRaisesRegex(NotOpen, "closed"):
                ask()

    def test_a_live_session_is_still_waited_for(self):
        with patch.object(claude.procs, "is_running", return_value=True):
            self.assertEqual(self.ad.answer(self.conv, self.receipt), dict(seen=True, done=False, text="I look at it."))

    def test_an_answer_that_was_finished_still_counts(self):
        self.status("idle")
        self.assertEqual(self.ad.answer(self.conv, self.receipt), dict(seen=True, done=True, text="I look at it."))


if __name__ == "__main__":
    unittest.main()
