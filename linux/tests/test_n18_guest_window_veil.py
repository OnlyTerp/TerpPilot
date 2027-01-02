"""Regression tests for guests.Work.one window-switching privacy and veiling."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fake import FakeDesktop, FakeScreen, row
from terp import guests
from terp.core import Step, WindowInfo


class DummyPilot:
    def __init__(self, desktop, private_keys=()):
        self.desktop = desktop
        self.private_keys = set(private_keys)
        self.screen = None
        self.shown_as = {}
        self.veiled_inputs = []

    def _check(self):
        pass

    def _off(self, obj):
        if isinstance(obj, WindowInfo):
            return "private" if obj.handle.key in self.private_keys else ""
        return "private" if getattr(obj, "key", None) in self.private_keys else ""

    def _veiled(self, s):
        self.veiled_inputs.append(s)
        if getattr(s, "blind", False):
            return WrappedBlind(s)
        return s

    def _read(self, s):
        s.read()


class WrappedBlind:
    def __init__(self, bare):
        self.bare = bare
        self.key = bare.key
        self.pid = bare.pid
        self.title = bare.title
        self.app = bare.app
        self.rows = bare.rows
        self.reads = 0

    def read(self):
        self.reads += 1
        self.bare.read()


class TrackingDesktop(FakeDesktop):
    def __init__(self, *screens, **named):
        super().__init__(*screens, **named)
        self.screen_calls = []

    def screen(self, w):
        self.screen_calls.append(w.handle.key)
        return w.handle


def test_guest_window_step_never_probes_private_windows():
    diary = FakeScreen([row(1, "text", "secret")], app="Diary", title="Secret Diary", key=1, pid=101)
    notes = FakeScreen([row(1, "button", "Save")], app="Notes", title="Public Notes", key=2, pid=102)
    desktop = TrackingDesktop(diary, notes=notes)
    pilot = DummyPilot(desktop, private_keys={1})
    work = guests.Work(pilot, guests.Guest())

    work.one(Step({"do": "window", "window": "Public Notes"}))

    assert 1 not in desktop.screen_calls, "desktop.screen() must not be called for private windows"
    assert pilot.screen is notes


def test_guest_window_step_veils_viewed_screen():
    notes = FakeScreen([row(1, "button", "Save")], app="Notes", title="Canvas App", key=2, pid=102)
    notes.blind = True
    desktop = TrackingDesktop(notes)
    pilot = DummyPilot(desktop)
    guest = guests.Guest()
    work = guests.Work(pilot, guest)

    work.one(Step({"do": "window", "window": "Canvas App"}))

    assert isinstance(pilot.screen, WrappedBlind)
    assert isinstance(guest.screen, WrappedBlind)
