"""The voice holds still while somebody may be talking. When the microphone goes away meanwhile, that has to be settled at once."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.voice import talk  # noqa: E402


@pytest.fixture
def holding():
    """A call in which the voice holds still because of a sound."""
    t = talk.Talk(dict(ears="off", echo="off"))
    held, hushed = [], []

    def hush():
        hushed.append(True)
        t.tongue.waiting = []
        return "First one.", "Second one."
    t.tongue.close()
    t.tongue = SimpleNamespace(speaking=True, waiting=["Second one."], speaker=SimpleNamespace(played=[], sink=""), spoken=[], pause=held.append, hush=hush, recent=lambda s=6: "", close=lambda: None)
    t.live = t.paused = True
    yield t, held, hushed
    t.close()


@pytest.mark.parametrize("gone", [lambda t: t.mute(True), lambda t: t._trouble("lost", "")])
def test_the_answer_goes_on_without_a_microphone(holding, gone):
    t, held, hushed = holding
    gone(t)
    assert held == [False] and not t.paused and not hushed and t.shown == "speaking"


@pytest.mark.parametrize("gone", [lambda t: t.mute(True), lambda t: t._trouble("lost", "")])
def test_after_a_stop_it_does_not_go_on(holding, gone):
    t, held, hushed = holding
    t.stop_at = talk.time.monotonic()
    gone(t)
    assert hushed and not held and not t.paused and not t.stop_at


def test_a_voice_that_talks_is_left_alone(holding):
    t, held, hushed = holding
    t.paused = False
    t.mute(True)
    t.mute(False)
    assert not held and not hushed


def jobs(t):
    return [t.line.get_nowait() for _ in range(t.line.qsize())]


@pytest.fixture
def silent(monkeypatch):
    def make(**settings):
        t = talk.Talk(dict(ears="off", voice="off", **settings))
        t.line.put(None)                                # nobody takes the jobs but the test
        for _ in range(200):
            if t.line.empty():
                break
            talk.time.sleep(.01)
        talk.time.sleep(.05)
        t.live = True
        made.append(t)
        return t
    made = []
    monkeypatch.setattr(talk.tongue_.Tongue, "warm", lambda self: None)
    yield make
    for t in made:
        t.live = False
        t.close()


def test_a_voice_in_the_middle_of_a_call_gets_echo_cancelling(silent):
    t = silent(echo="auto")
    t.change(voice="auto")
    assert jobs(t) == [t._close_all, t._open]


def test_the_microphone_stays_open_where_nothing_changes_for_it(silent):
    t = silent(echo="off")
    t.change(voice="auto")
    assert not jobs(t)
    t = silent(echo="auto")
    t.change(speed=120)
    assert not jobs(t)
