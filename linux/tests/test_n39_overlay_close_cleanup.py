"""Overlay.close must cancel its active GLib animation timer and clear stale marks."""
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.ui import overlay


class FakePane:
    def __init__(self):
        self.glass = True
        self.visible = True
        self.destroyed = False
        self.draws = 0

    def get_visible(self):
        return self.visible

    def show(self):
        self.visible = True

    def queue_draw(self):
        self.draws += 1

    def destroy(self):
        self.destroyed = True
        self.visible = False


def test_overlay_close_cancels_running_timer_and_clears_state(monkeypatch):
    next_id = [10]
    active = {}
    removed = []

    def timeout_add(ms, fn):
        tid = next_id[0]
        next_id[0] += 1
        active[tid] = fn
        return tid

    def source_remove(tid):
        removed.append(tid)
        active.pop(tid, None)
        return True

    fake_glib = types.SimpleNamespace(timeout_add=timeout_add, source_remove=source_remove)
    monkeypatch.setattr(overlay.look, "GLib", fake_glib, raising=False)
    monkeypatch.setattr(overlay.look, "KIND", "wayland")
    monkeypatch.setattr(overlay.look, "still", lambda: False)

    ov = overlay.Overlay(host={"pointer": True})
    pane = FakePane()
    geom = types.SimpleNamespace(x=0, y=0, width=1920, height=1080)
    monkeypatch.setattr(ov, "_ready", lambda: setattr(ov, "panes", [(pane, geom)]))

    ov.touch((100, 100, 80, 40), amber=True)
    ov.mark((200, 200, 60, 30), "target")
    ov.carried = ("surface", 10.0, 20.0)

    timer_id = ov.running
    assert timer_id > 0
    assert timer_id in active

    ov.close()

    assert pane.destroyed is True
    assert ov.running == 0
    assert timer_id in removed
    assert timer_id not in active
    assert ov.rings == []
    assert ov.touched is None
    assert ov.pointer is None
    assert ov.badges == []
    assert ov.carried is None

    # Idempotent second close must not call source_remove again.
    ov.close()
    assert removed == [timer_id]
