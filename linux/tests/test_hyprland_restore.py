"""Hyprland without Hyprland: a window that filled the screen comes back to the size it had before."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.core import Rect  # noqa: E402
from terp.desktops.hyprland import Hyprland  # noqa: E402

AT = "0xaaa"


class Fake(Hyprland):
    """One floating window: while it is maximized or full screen, its own size is not reported."""

    def __init__(self):
        super().__init__("unused")
        self.own, self.full = [100, 100, 600, 400], 0

    def _ask(self, text, patience=2):
        space = dict(id=1, name="1")
        place = [0, 0, 1920, 1080] if self.full else self.own
        window = dict(address=AT, at=place[:2], size=place[2:], workspace=space, floating=True, monitor=0, fullscreen=self.full, pid=5)
        screen = dict(id=0, name="A", width=1920, height=1080, x=0, y=0, activeWorkspace=space, reserved=[0, 0, 0, 0], scale=1.0, transform=0, focused=True)
        if text.startswith("j/"):
            return json.dumps(dict(monitors=[screen], clients=[window], activewindow=window)[text[2:]])
        do, _, more = text.removeprefix("dispatch ").partition(" ")
        if do == "fullscreenstate":
            self.full = int(more.split()[0])
        elif do in ("resizewindowpixel", "movewindowpixel"):
            n = [int(v) for v in more.split(",")[0].split()[1:]]
            self.own = [*self.own[:2], *n] if do.startswith("resize") else [*n, *self.own[2:]]
        return "ok"


@pytest.mark.parametrize("large", ["maximize", "fullscreen"])
@pytest.mark.parametrize("change", [lambda d: d.act(AT, "left half"), lambda d: d.move(AT, Rect(10, 20, 300, 200))])
def test_restore_after_full_screen(large, change):
    d = Fake()
    d.act(AT, large)
    change(d)
    assert d.own != [100, 100, 600, 400] and not d.full
    d.act(AT, "restore")
    assert d.own == [100, 100, 600, 400]
