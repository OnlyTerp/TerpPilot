import os
from types import SimpleNamespace

import pytest

from terp.core import Trouble
from terp.desktops import wayland


def test_failed_receive_closes_both_pipe_ends(monkeypatch):
    fds = []
    pipe = os.pipe2

    def remember(flags):
        fds.extend(pipe(flags))
        return tuple(fds)

    class Offer:
        def receive(self, kind, fd):
            raise Trouble("offer gone")

    device = SimpleNamespace()
    offer = Offer()

    def wait(ready, timeout):
        device.on("data_offer", offer)
        offer.on("offer", "text/plain")
        device.on("selection", offer)
        return ready()

    way = SimpleNamespace(seat=None, wait=wait, close=lambda: None)
    manager = SimpleNamespace(get_data_device=lambda _: device)
    monkeypatch.setattr(wayland, "Wayland", lambda: way)
    monkeypatch.setattr(wayland, "_control", lambda _: manager)
    monkeypatch.setattr(os, "pipe2", remember)
    with pytest.raises(Trouble, match="offer gone"):
        wayland.clipboard_all()
    assert len(fds) == 2
    leaked = []
    for fd in fds:
        try:
            os.close(fd)
        except OSError:
            continue
        leaked.append(fd)
    assert not leaked
