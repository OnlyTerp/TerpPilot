"""Regression test for starting Parts.voice when `speaks` is enabled from text-only mode."""
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from terp import wiring
from terp.core import Trouble


class FakeSettings(dict):
    def __init__(self, **values):
        super().__init__(values)
        self._watchers = []

    def on_change(self, fn):
        self._watchers.append(fn)

    def set(self, **values):
        self.update(values)
        for fn in list(self._watchers):
            fn(set(values))


class FakeApp:
    def __init__(self):
        self.came_events = []
        self.changed_events = []
        self.voice_came = threading.Event()

    def came(self, name):
        self.came_events.append(name)
        if name == "voice":
            self.voice_came.set()

    def changed(self, names):
        self.changed_events.append(set(names))


class FakeTalk:
    def __init__(self):
        self.changes = []

    def change(self, **kw):
        self.changes.append(kw)

    def close(self):
        pass


def test_enabling_speaks_from_text_only_starts_voice(monkeypatch):
    settings = FakeSettings(ears="off", speaks=False)
    app = FakeApp()
    parts = wiring.Parts(settings=settings, made={"services": None, "desktop": None, "pilot": None, "keys": None}, tests=True)
    parts.app = app
    settings.on_change(parts._changed)

    started = []

    def fake_voice():
        if parts.settings.get("ears") in ("none", "off") and not parts.settings.get("speaks"):
            raise Trouble("it is switched off in the settings")
        v = FakeTalk()
        started.append(v)
        return v

    monkeypatch.setattr(parts, "_voice", fake_voice)

    try:
        # Initial startup with ears="off" and speaks=False leaves voice disabled.
        parts._part("voice", parts._voice)
        assert parts.voice is None
        assert "voice" in parts.problems

        app.voice_came.clear()
        # User enables "Answer out loud" at runtime.
        settings.set(speaks=True)
        assert app.voice_came.wait(2.0), "enabling speaks did not trigger voice startup"
        assert parts.events["voice"].wait(2.0)
        assert parts.voice is not None and len(started) == 1
        assert "voice" not in parts.problems
    finally:
        parts.close()
