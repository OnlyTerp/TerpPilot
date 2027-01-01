from types import SimpleNamespace

import pytest

from terp.core import Unsure
from terp.desktops import kwin


@pytest.mark.parametrize("already_open", [True, False])
def test_close_distinguishes_existing_and_new_dialogs(monkeypatch, already_open):
    window = {"id": "editor", "over": ""}
    child = {"id": "tools", "over": "editor"}
    windows = [window, child] if already_open else [window]
    desk = kwin.KWin.__new__(kwin.KWin)

    def ask(action, **kwargs):
        if action == "one":
            return window
        if action == "list":
            return windows.copy()
        assert action == "close"
        if not already_open:
            windows.append(child)

    desk._ask = ask
    clock = iter(range(10))
    monkeypatch.setattr(kwin, "time", SimpleNamespace(monotonic=clock.__next__, sleep=lambda _: None))
    if already_open:
        with pytest.raises(Unsure):
            desk.act("editor", "close")
    else:
        desk.act("editor", "close")
