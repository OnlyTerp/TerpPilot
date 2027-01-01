"""One player that closes when it is told to stop does not keep the others playing."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.core import Trouble, Unsure  # noqa: E402
from terp.services.bus import Refused  # noqa: E402
from terp.services.players import HEAD, PLAYER, Players  # noqa: E402


class Bus:
    """Three players. `closes` is gone after its order, `stuck` ignores it."""

    def __init__(self, closes="", stuck=""):
        self.state, self.closes, self.stuck = {"Radio": "Playing", "Music": "Playing", "Video": "Playing"}, closes, stuck

    def names(self):
        return [HEAD + n for n in self.state]

    def pid(self, owner):
        return 1

    def all(self, owner, path, iface, **kw):
        name = owner.removeprefix(":")
        if name not in self.state:
            raise Refused("gone", "org.freedesktop.DBus.Error.ServiceUnknown")
        return dict(PlaybackStatus=self.state[name]) if iface == PLAYER else dict(Identity=name)

    def call(self, dest, path, method, sig="", args=(), **kw):
        if method.endswith("GetNameOwner"):
            if args[0].removeprefix(HEAD) not in self.state:
                raise Refused("gone", "org.freedesktop.DBus.Error.NameHasNoOwner")
            return ":" + args[0].removeprefix(HEAD)
        name = dest.removeprefix(":")
        if name == self.closes:
            del self.state[name]
        elif name != self.stuck:
            self.state[name] = "Paused"


@pytest.mark.parametrize("closes", ["Radio", "Music", "Video"])
def test_the_others_are_paused(closes):
    bus = Bus(closes)
    with pytest.raises(Unsure, match=closes):           # still told: nobody saw that one pause
        Players(bus).do("pause")
    assert len(bus.state) == 2 and set(bus.state.values()) == {"Paused"}


def test_one_that_plays_on_is_what_counts():
    bus = Bus("Music", "Radio")
    with pytest.raises(Trouble, match="Radio did not pause"):
        Players(bus).do("pause")
    assert bus.state == {"Radio": "Playing", "Video": "Paused"}


def test_all_paused():
    bus = Bus()
    said, done = Players(bus).do("pause")
    assert said == "" and len(done) == 3 and set(bus.state.values()) == {"Paused"}
