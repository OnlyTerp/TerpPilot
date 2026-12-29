"""Socket action preconditions checked on TerpPilot's own turn."""
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import terp.app as app_module
from terp.app import Assistant
from terp.run import Desk


def make_app():
    voice = SimpleNamespace(start=lambda: None, stop=lambda: None, mute=lambda on: None, press=lambda: None,
                            release=lambda: None, hush=lambda: None, release_hold=lambda: None)
    parts = SimpleNamespace(
        settings={}, services=None, voice=voice, pilot=None,
        later=lambda *a: None, hush=lambda: None, tests=True, away=None,
        deaf=lambda: False, desktop=SimpleNamespace(current=lambda: None),
        brains=SimpleNamespace(warm=lambda: None), took={}, problems={}, told=lambda: {},
    )
    return Assistant(parts)


USER = SimpleNamespace(by_hand=lambda: True)


def call(app, **message):
    return Desk(app).handle(message, USER, lambda _: True)


@pytest.fixture
def app():
    a = make_app()
    a._thread.start()
    try:
        yield a
    finally:
        a.over.set()
        a._do(lambda: None)
        a._thread.join(2)


def test_guard_cannot_run_on_a_socket_thread_after_shutdown():
    a = make_app()
    a.over.set()
    assert not call(a, cmd="talk", want=True)["ok"]
    assert not a.open


def test_want_does_not_report_a_blocked_change_as_done(app):
    app.locked = True
    assert not call(app, cmd="talk", want=True)["ok"]
    assert not app.open
    assert not call(app, cmd="mute", want=True)["ok"]
    assert not app.muted


def test_agent_cannot_use_guards_to_query_hidden_state(app):
    app.settings["agents"] = True
    assert "guards" not in call(app, cmd="status", agent=True)
    assert not call(app, cmd="talk", agent=True, want=True, expect={"muted": False})["ok"]
    assert not app.open


def test_mute_want_and_expectation(app):
    assert call(app, cmd="talk", want=True)["ok"]
    assert call(app, cmd="mute", want=True, expect={"open": True, "muted": False, "asked": None})["ok"]
    assert app.muted is True
    assert not call(app, cmd="mute", want=False, expect={"open": True, "muted": False, "asked": None})["ok"]
    assert app.muted is True
    assert not call(app, cmd="mute", want="yes", expect={"open": True, "muted": True, "asked": None})["ok"]
    assert not call(app, cmd="mute", want=False, expect={"open": True, "muted": True, "asked": None, "extra": 1})["ok"]
    assert not call(app, cmd="mute", want=False, expect=[])["ok"]
    assert not call(app, cmd="mute", want=False, expect={"open": "yes", "muted": True, "asked": None})["ok"]
    assert not call(app, cmd="mute", want=False, expect={"open": True, "muted": True, "asked": 1.5})["ok"]


def test_talk_want_and_expectation(app):
    assert call(app, cmd="talk", want=True)["ok"]
    assert call(app, cmd="talk", want=False, expect={"open": True, "asked": None})["ok"]
    assert app.open is False
    assert not call(app, cmd="talk", want=True, expect={"open": True, "asked": None})["ok"]
    assert app.open is False
    assert call(app, cmd="talk", want=True, expect={"open": False, "asked": None})["ok"]
    assert app.open is True and app.phase == "listening"
    assert not call(app, cmd="talk", want=True, expect={"open": False, "asked": None})["ok"]


def test_stop_needs_the_same_question(app):
    asked = time.time()
    app.phase, app.open, app.muted, app.asked_at = "holding", True, False, asked
    stopped = []
    app._stop = lambda: stopped.append(True)
    assert not call(app, cmd="stop", expect={"asked": 41.0})["ok"]
    assert not call(app, cmd="stop", expect={"asked": None})["ok"]
    assert stopped == []
    assert call(app, cmd="stop", expect={"asked": asked})["ok"]
    assert stopped == [True]
    app.phase = "working"
    assert call(app, cmd="stop", expect={"asked": None})["ok"]
    assert stopped == [True, True]
    assert not call(app, cmd="stop", expect={"asked": asked})["ok"]


def test_empty_expect_and_want_on_stop_are_refused(app):
    app.phase, app.open, app.muted = "asleep", False, False
    assert not call(app, cmd="stop", expect={})["ok"]
    assert not call(app, cmd="stop", want=True, expect={"asked": None})["ok"]
    assert not call(app, cmd="talk", want=True, expect={})["ok"]


def test_guard_runs_on_started_loop_after_queued_state_change():
    app = make_app()
    app._thread.start()
    gate, entered = threading.Event(), threading.Event()
    try:
        app._do(lambda: (entered.set(), gate.wait(2)))
        assert entered.wait(2)
        app._do(lambda: setattr(app, "open", True))
        result = []
        worker = threading.Thread(target=lambda: result.append(app.guarded("talk", False, {"open": False, "asked": None})), daemon=True)
        worker.start()
        deadline = time.monotonic() + 2
        while app._line.qsize() < 2 and time.monotonic() < deadline:
            time.sleep(.001)
        gate.set()
        worker.join(2)
        assert result == [(False, "The state changed.")], result
    finally:
        gate.set()
        app.over.set()
        app._thread.join(2)


def test_guard_timeout_cancels_before_go_runs(monkeypatch):
    monkeypatch.setattr(app_module, "GUARD_WAIT", .2)
    app = make_app()
    app._thread.start()
    gate, entered, drained = threading.Event(), threading.Event(), threading.Event()
    try:
        app._do(lambda: (entered.set(), gate.wait(2)))
        assert entered.wait(2)
        assert app.guarded("talk", True, {"open": False, "asked": None}) == (False, "TerpPilot did not answer.")
        gate.set()
        app._do(drained.set)
        assert drained.wait(2)
        assert app.open is False
    finally:
        gate.set()
        app.over.set()
        app._thread.join(2)


def test_claimed_guard_waits_for_action_to_finish(monkeypatch):
    monkeypatch.setattr(app_module, "GUARD_WAIT", .1)
    app = make_app()
    app.phase, app.open, app.muted = "asleep", False, False
    entered, release = threading.Event(), threading.Event()
    app._stop = lambda: (entered.set(), release.wait(2))
    app._thread.start()
    result = []
    try:
        worker = threading.Thread(target=lambda: result.append(app.guarded("stop", None, {"asked": None})), daemon=True)
        worker.start()
        assert entered.wait(2)
        time.sleep(.25)
        assert worker.is_alive() and result == []
        release.set()
        worker.join(2)
        assert result == [(True, None)], result
    finally:
        release.set()
        app.over.set()
        app._thread.join(2)
