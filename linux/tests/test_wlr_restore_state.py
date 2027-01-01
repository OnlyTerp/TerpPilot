from types import SimpleNamespace

import pytest

from terp.core import Trouble
from terp.desktops.wlr import Wlr


@pytest.mark.parametrize("accepted", [False, True])
def test_restore_checks_that_fullscreen_ended(accepted):
    desk = Wlr.__new__(Wlr)
    top = {"number": 1, "states": {"fullscreen"}, "thing": SimpleNamespace(version=2)}
    desk.tops = {1: top}
    desk.cosmic = False
    desk._top = desk.tops.__getitem__
    desk.way = SimpleNamespace(wait=lambda condition, timeout: condition())
    calls = []

    def request(window, action):
        calls.append(action)
        if accepted:
            window["states"].clear()

    desk._call = request
    if accepted:
        desk.act(1, "restore")
    else:
        with pytest.raises(Trouble, match="full screen"):
            desk.act(1, "restore")
    assert calls == ["unset_fullscreen"]
