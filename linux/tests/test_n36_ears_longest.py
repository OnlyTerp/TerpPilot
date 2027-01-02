"""Regression test for LONGEST phrase chunking in ears.Ears._listen."""
import sys
import threading
import time
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.voice import ears


def _frame(amp: int) -> bytes:
    return np.full(ears.WINDOW, amp, dtype=np.int16).tobytes()


class _FakeGate:
    failed = False

    def talks(self, window, top: float):
        level = float(np.sqrt(np.mean(window * window)))
        return level > 0.05, level


def _run_case(monkeypatch, *, slow_first_read: bool):
    monkeypatch.setattr(ears, "Gate", _FakeGate)
    monkeypatch.setattr(ears, "spot", lambda settings: None)

    done = threading.Event()
    finals: list[str] = []
    block_first = threading.Event()
    first_entered = threading.Event()

    class _FakeModel:
        near = False

        def __init__(self):
            self.calls = 0

        def read(self, sound, language: str = "") -> str:
            self.calls += 1
            if slow_first_read and self.calls == 1:
                first_entered.set()
                block_first.wait(5)
            vals = np.abs(sound)
            parts = []
            if np.any((vals > 0.15) & (vals < 0.25)):
                parts.append("send it to")
            if np.any(vals > 0.30):
                parts.append("the")
            return " ".join(parts)

        def close(self) -> None:
            pass

    monkeypatch.setattr(ears, "load", lambda settings: _FakeModel())

    def heard(text: str, final: bool) -> None:
        if final:
            finals.append(text)
            done.set()

    e = ears.Ears(heard, settings={"ears": "local", "language": "en"})
    e.warm()
    assert e.ready.wait(5)
    try:
        t = 100.0
        part_one = _frame(6000)   # ~0.183 -> "send it to"
        dip = _frame(2000)        # ~0.061 -> still talking (>0.05), quietest cut point
        part_two = _frame(12000)  # ~0.366 -> "the"
        quiet = _frame(0)

        if slow_first_read:
            # 685 loud windows + 2 quiet windows hits EARLY (read_at=687) right before LONGEST (688).
            # Keep _read busy on a preview call so the read_at job is queued when LONGEST cuts.
            for _ in range(670):
                t += 0.032
                e.feed(part_one, t)
            for _ in range(3):
                t += 0.032
                e.feed(dip, t)
            for _ in range(12):
                t += 0.032
                e.feed(part_two, t)
            assert first_entered.wait(5)
            for _ in range(10):
                t += 0.032
                e.feed(quiet, t)
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline and not e.sound.empty():
                time.sleep(0.01)
            time.sleep(0.05)
            block_first.set()
            for _ in range(80):
                t += 0.032
                e.feed(quiet, t)
                if done.wait(0.01):
                    break
        else:
            # 675 loud windows + 4 quiet windows: EARLY fires and returns "send it to the"
            # (patience 2.0s = 63 quiet windows). Continuing silence crosses LONGEST (688).
            for _ in range(670):
                t += 0.032
                e.feed(part_one, t)
            for _ in range(5):
                t += 0.032
                e.feed(part_two, t)
            for _ in range(4):
                t += 0.032
                e.feed(quiet, t)
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline and not e.jobs.idle:
                time.sleep(0.01)
            time.sleep(0.05)
            for _ in range(80):
                t += 0.032
                e.feed(quiet, t)
                if done.wait(0.01):
                    break

        assert done.wait(3), "phrase never finalized after LONGEST cut during trailing silence"
        assert finals == ["send it to the"]
    finally:
        block_first.set()
        e.close()


def test_longest_cut_during_patience_does_not_duplicate_speech(monkeypatch):
    _run_case(monkeypatch, slow_first_read=False)


def test_longest_cut_while_read_queued_does_not_hang(monkeypatch):
    _run_case(monkeypatch, slow_first_read=True)
