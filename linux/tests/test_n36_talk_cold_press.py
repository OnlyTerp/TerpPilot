"""Regression test for push-to-talk after a cold hold in talk.Talk.press."""
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.voice import mic, talk


def _until(check, wait: float = 2.0) -> bool:
    end = time.monotonic() + wait
    while time.monotonic() < end:
        if check():
            return True
        time.sleep(0.01)
    return bool(check())


class _FakeMic:
    def __init__(self, frame, trouble, device=""):
        self.frame = frame
        self.trouble = trouble
        self.device = device
        self.open = False
        self.delivery_lock = None

    def start(self) -> None:
        self.open = True

    def stop(self) -> None:
        self.open = False

    def discard(self) -> None:
        pass


@pytest.mark.parametrize("live_call", [False, True])
def test_press_reopens_mic_after_cold_hold(monkeypatch, live_call):
    opened: list[_FakeMic] = []
    alarms: list = []

    def make_mic(frame, trouble, device=""):
        m = _FakeMic(frame, trouble, device)
        opened.append(m)
        return m

    def make_timer(delay, fn):
        return SimpleNamespace(start=lambda: alarms.append(fn))

    monkeypatch.setattr(mic, "Mic", make_mic)
    monkeypatch.setattr(talk.threading, "Timer", make_timer)

    t = talk.Talk({"ears": "local", "echo": "off", "voice": "off", "mode": "push"})
    # Keep ears unready to simulate a cold start where local model loading is still in progress.
    monkeypatch.setattr(t.ears, "warm", lambda: None)
    monkeypatch.setattr(t.ears, "reset", lambda *a, **k: None)
    monkeypatch.setattr(t.ears, "hold", lambda *a, **k: None)
    monkeypatch.setattr(t.ears, "feed", lambda *a, **k: None)
    monkeypatch.setattr(t.tongue, "warm", lambda: None)
    try:
        if live_call:
            t.start()
            assert _until(lambda: len(opened) == 1 and opened[0].open)

        t.press()
        assert _until(lambda: len(opened) == 1 and opened[0].open)

        t.release_hold()
        assert len(alarms) == 1
        alarms[0]()
        assert t.capture_done and not opened[0].open

        # First cold hold settles (e.g. nothing heard), without calling stop().
        t._nothing()
        assert not t.held

        # A subsequent push-to-talk press must clear capture_done and open a new mic stream.
        t.press()
        assert not t.capture_done
        assert _until(lambda: len(opened) == 2 and opened[1].open)
    finally:
        t.close()
