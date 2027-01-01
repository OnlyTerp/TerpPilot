from types import SimpleNamespace

import pytest

from terp.core import Trouble
from terp.hands import kwin, portal
from terp.hands.keymap import Keymap


def test_cached_map_loses_certainty_when_kde_stops_reporting(monkeypatch):
    try:
        keys = Keymap.named("us,fr")
    except Trouble:
        pytest.skip("requires US and French XKB layouts")
    hands = kwin.FakeInputHands()
    hands._map = keys
    hands._seen = kwin.time.monotonic()
    replies = iter([(), (1,), (9,)])
    bus = SimpleNamespace(call=lambda *args, **kwargs: next(replies))
    monkeypatch.setattr(portal.Bus, "get", lambda: bus)
    with pytest.raises(Trouble, match="layout"):
        hands._keys().code("a")
    assert hands._keys().code("a") == 16
    assert keys.sure
    assert not hands._keys().sure
