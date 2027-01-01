"""The system drops a place that it was told last. The user may have moved the pointer away since, so it has to be told in another way."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.core import Rect  # noqa: E402
from terp.hands import uinput  # noqa: E402


class System:
    """A mouse as the system keeps it: for each axis only what is different from the last one gets through."""
    def __init__(self):
        self.axes, self.pointer, self.did = {0: 0, 1: 0}, None, []

    def send(self, *events):
        moved = False
        for kind, code, value in events:
            if kind == uinput.EV_ABS:
                assert 0 <= value <= uinput.SPAN
                moved |= self.axes[code] != value
                self.axes[code] = value
            else:
                self.did.append((kind, code, value, self.pointer))
        if moved:
            self.pointer = self.axes[0], self.axes[1]

    def close(self):
        pass


@pytest.fixture
def mouse(monkeypatch):
    monkeypatch.setattr(uinput.time, "sleep", lambda s: None)
    h = uinput.UinputHands()
    h.desktop = lambda: Rect(0, 0, 1920, 1080)
    h._keyboard, h._mouse = System(), System()
    return h


@pytest.mark.parametrize("x, y", [(500, 400), (0, 0), (1919, 1079)])
def test_it_points_there_again_after_the_user_moved_the_mouse(mouse, x, y):
    mouse._move(x, y)
    there = mouse._mouse.pointer
    mouse._mouse.pointer = "where the user put it"
    mouse._move(x, y)
    assert mouse._mouse.pointer == there


def test_the_wheel_turns_over_the_same_window_twice(mouse):
    for _ in range(2):
        mouse._move(500, 400)
        mouse._wheel(0, 1)
        mouse._mouse.pointer = "where the user put it"
    first, second = mouse._mouse.did
    assert first == second


def test_another_place_is_told_once(mouse, monkeypatch):
    told = []
    monkeypatch.setattr(mouse._mouse, "send", lambda *events: told.append(events))
    mouse._move(500, 400)
    mouse._move(501, 400)
    assert len(told) == 2


def test_a_new_mouse_knows_no_place(mouse):
    mouse._move(500, 400)
    mouse.close()
    mouse._mouse = System()
    mouse._move(500, 400)
    assert mouse._mouse.pointer
