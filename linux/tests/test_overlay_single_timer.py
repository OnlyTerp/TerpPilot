from types import SimpleNamespace
from unittest.mock import Mock

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.ui import overlay


def test_overlay_schedules_one_successor_per_frame(monkeypatch):
    pending = []

    def schedule(delay, callback):
        pending.append(callback)
        return len(pending)

    monkeypatch.setattr(overlay.look, "GLib", SimpleNamespace(timeout_add=schedule), raising=False)
    monkeypatch.setattr(overlay, "time", SimpleNamespace(monotonic=lambda: 10.0))
    layer = overlay.Overlay(None)
    pane = Mock(glass=True)
    layer.panes = [(pane, None)]
    layer.rings = [dict(at=10, end=19)]
    layer._run()
    layer._run()
    pane.queue_draw.assert_called_once()
    assert pending == [layer._step]
    assert pending.pop()() is False
    assert pending == [layer._step]
