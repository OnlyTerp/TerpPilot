"""Sway without sway: a window that filled the screen comes back to the size it had before."""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.core import Rect  # noqa: E402
from terp.desktops.sway import OUTPUTS, RUN, TREE, VERSION, Sway  # noqa: E402

SCREEN = [0, 0, 1920, 1080]


class Ipc:
    """One floating window, as sway reports it: full screen hides its own size until that ends."""

    def __init__(self, path=None):
        self.own, self.full = [100, 100, 600, 400], 0

    def ask(self, kind, text=""):
        box = lambda v: dict(zip(("x", "y", "width", "height"), v))         # noqa: E731
        if kind == VERSION:
            return dict(variant="sway")
        if kind == OUTPUTS:
            return [dict(name="A", active=True, rect=box(SCREEN))]
        if kind == TREE:
            window = dict(id=5, type="floating_con", pid=9, app_id="foot", fullscreen_mode=self.full, rect=box(SCREEN if self.full else self.own))
            return dict(id=1, type="root", nodes=[dict(id=3, type="workspace", name="1", rect=box(SCREEN), nodes=[], floating_nodes=[window])])
        assert kind == RUN
        for do in text.split("; "):
            n = [int(v) for v in re.findall(r"(-?\d+) px", do)]
            if "fullscreen" in do:
                self.full = int("enable" in do)
            elif "resize" in do:
                self.own[2:] = n
            elif "move absolute" in do:
                self.own[:2] = n
        return [dict(success=True)]


@pytest.fixture
def sway(monkeypatch):
    monkeypatch.setattr("terp.desktops.sway.Ipc", Ipc)
    return Sway()


@pytest.mark.parametrize("change", [lambda d: d.act(5, "left half"), lambda d: d.move(5, Rect(10, 20, 300, 200))])
def test_restore_after_full_screen(sway, change):
    sway.act(5, "fullscreen")
    change(sway)
    assert sway.ipc.own != [100, 100, 600, 400] and not sway.ipc.full
    sway.act(5, "restore")
    assert sway.ipc.own == [100, 100, 600, 400]
