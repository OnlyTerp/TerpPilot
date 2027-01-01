"""Asking for the workspace that is already there. i3, Sway and Hyprland have a setting with which that leads back to the one before."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.services import looks                     # noqa: E402


class Desk:
    """One that goes back and forth."""
    def __init__(self, now, before):
        self.now, self.before = now, before

    def to(self, n):
        self.now, self.before = (self.before if n == self.now else n), self.now

    def tool(self, *args, **_):
        if args[1:] == ("-t", "get_workspaces"):
            return json.dumps([dict(num=n, name=f"{n}: web" if n == 3 else str(n), output="A", focused=n == self.now) for n in (1, 3)])
        if args[1:] == ("activeworkspace", "-j"):
            return json.dumps(dict(id=self.now))
        self.to(int(args[-1].split()[-1].strip('"').split(":")[0]))
        return "ok" if args[0] == "hyprctl" else '[{"success": true}]'


@pytest.fixture(params=["i3", "sway", "hyprland"])
def desk(request, monkeypatch):
    d = Desk(3, 1)
    monkeypatch.setattr(looks, "desk", lambda: request.param)
    monkeypatch.setattr(looks, "tool", d.tool)
    return d


def test_it_stays_where_it_is(desk):
    assert looks.Spaces(None, None).go(3) is None
    assert desk.now == 3


def test_another_one_still_works(desk):
    spaces = looks.Spaces(None, None)
    back = spaces.go(1)
    assert desk.now == 1 and back
