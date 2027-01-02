"""Regression test for preserving speaking state across Bar.show updates."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.ui import bar


def _make_bar(monkeypatch):
    timers: list[tuple[int, object]] = []
    removed: list[int] = []

    def timeout_add(ms, fn):
        timers.append((ms, fn))
        return len(timers)

    monkeypatch.setattr(bar.look, "GLib", SimpleNamespace(
        timeout_add=timeout_add,
        source_remove=removed.append,
    ), raising=False)

    b = bar.Bar.__new__(bar.Bar)
    b.host = SimpleNamespace(get=lambda key, default=None: default)
    b.state, b.text, b.sub, b.goal, b.took, b.undo = "hidden", "", "", "", None, False
    b.muted, b.talks = False, False
    b.steps, b.since, b.answer, b.asked_at, b.fix, b.page = [], 0.0, None, 0.0, "", ""
    b.near = b.has_keys = b.moving = False
    b.under = ("hidden", {})
    b.going = b.clock = 0
    b.new = 1.0
    b.entry = Mock()
    b.entry.get_text.return_value = ""
    b.asked = Mock()
    b.asked.get_text.return_value = ""
    b.win = Mock()
    b._keys = Mock()
    b._clock = Mock()
    b.refresh = Mock()
    b._announce = Mock()
    return b, timers, removed


def test_show_preserves_speaking_when_key_omitted(monkeypatch):
    b, timers, _ = _make_bar(monkeypatch)

    # Voice begins speaking, then trouble or listening status arrives without a `speaking` kwarg.
    b.speaking(True)
    assert b.talks is True

    b.show("trouble", text="Could not open that app.")
    assert b.talks is True
    assert timers == [], "bar must not schedule auto-hide while still speaking"

    b.show("listening", text="hearing", muted=False)
    assert b.talks is True

    # Explicit speaking=False or hiding clears the speaking flag and allows auto-hide.
    b.show("done", text="Done.", speaking=False)
    assert b.talks is False
    assert len(timers) == 1

    b.speaking(True)
    b.show("hidden", True)
    assert b.talks is False
