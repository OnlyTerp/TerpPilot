"""What a changed setting starts."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import wiring  # noqa: E402


class Settings(dict):
    def set(self, **new):
        self.update(new)
        self.told(set(new))


def test_answers_out_loud_can_be_switched_on_later(monkeypatch):
    """Ears off and answers silent: nothing to start. The speaker button alone then has to bring the voice."""
    settings = Settings(ears="none", speaks=False)
    parts = wiring.Parts(settings, tests=True)
    parts.app, settings.told = SimpleNamespace(came=lambda name: None, changed=lambda names: None), parts._changed
    parts._part("voice", parts._voice)
    assert parts.voice is None and "switched off" in parts.why("voice")
    started = object()
    monkeypatch.setattr(parts, "_voice", lambda: started)
    settings.set(speaks=True)
    assert parts.events["voice"].wait(3)
    assert parts.voice is started and not parts.why("voice")


def test_a_voice_that_is_there_is_left_alone(monkeypatch):
    settings = Settings(ears="none", speaks=False)
    parts = wiring.Parts(settings, tests=True)
    parts.app, settings.told = SimpleNamespace(came=lambda name: None, changed=lambda names: None), parts._changed
    parts.voice = there = object()                  # it has no change()
    later = []
    monkeypatch.setattr(parts, "later", lambda fn, *more: later.append(fn))
    settings.set(speaks=True)
    settings.set(speaks=False)
    assert parts.voice is there and not later
