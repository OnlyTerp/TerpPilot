"""Codex _rpc and turn-drain loops must enforce their deadlines even while notifications keep arriving."""
import queue
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.brains import codex
from terp.brains.program import Gone, Program


class ChattyProgram:
    """Uses the real Program.next() timeout clamping against a stream of queued notifications."""

    def __init__(self, messages, tick):
        self.lines = queue.SimpleQueue()
        for m in messages:
            self.lines.put(m)
        self._tick = tick
        self.running = True
        self.killed = False
        self.sent = []
        self.next_calls = 0

    @property
    def said(self):
        return "eof"

    def send(self, o, off=lambda: False, seconds=20):
        self.sent.append(o)

    def next(self, seconds):
        self.next_calls += 1
        self._tick()
        return Program.next(self, seconds)

    def kill(self):
        self.killed = True
        self.running = False


def test_codex_rpc_enforces_deadline_during_notification_stream(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(codex.time, "monotonic", lambda: now[0])

    # 20 notifications queued, each advancing the clock by 0.4s, with no reply to the RPC.
    msgs = [{"method": "item/agentMessage/delta", "params": {"delta": "x"}} for _ in range(20)] + [None]
    p = ChattyProgram(msgs, tick=lambda: now.__setitem__(0, now[0] + 0.4))
    brain = codex.CodexBrain("gpt-test", "rules")

    with pytest.raises(Gone, match="no answer to account/read"):
        brain._rpc(p, "account/read", {}, seconds=1.0)

    # Deadline is 1.0s; at 0.4s per notification, at most 3 reads happen before left <= 0.
    assert p.next_calls <= 3
    assert now[0] < 102.0


def test_codex_ask_turn_drain_drops_stalled_process_at_deadline(monkeypatch):
    now = [200.0]
    monkeypatch.setattr(codex.time, "monotonic", lambda: now[0])

    # Old process keeps emitting notifications from an interrupted turn without turn/completed.
    stalled_msgs = [{"method": "item/agentMessage/delta", "params": {"delta": "stale"}} for _ in range(20)] + [None]
    stalled = ChattyProgram(stalled_msgs, tick=lambda: now.__setitem__(0, now[0] + 2.0))

    fresh_msgs = [
        {"id": 1, "result": {"thread": {"id": "t-new"}}},
        {"id": 2, "result": {"turn": {"id": "n-new"}}},
        {"method": "item/completed", "params": {"threadId": "t-new", "turnId": "n-new", "item": {"type": "agentMessage", "text": "ok", "phase": "final_answer"}}},
    ]
    fresh = ChattyProgram(fresh_msgs, tick=lambda: now.__setitem__(0, now[0] + 0.01))

    brain = codex.CodexBrain("gpt-test", "rules")
    brain.p = stalled
    brain.thread = "t-old"
    brain.turn = "n-old"

    starts = [stalled, fresh]
    monkeypatch.setattr(brain, "_start", lambda off: starts.pop(0))

    assert brain.ask("hello") == "ok"
    assert stalled.killed is True
    assert stalled.next_calls <= 3
