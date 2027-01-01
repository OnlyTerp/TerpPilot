"""NixOS starts swaylock and others through a small script, and the program itself is then called ".swaylock-wrapped". The processes are made up here: a real one would lock the other tests that run meanwhile."""
import io
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import away                               # noqa: E402


def seen(monkeypatch, name, uid=None):
    """Is it a locker, if this is all that runs? The kernel keeps 15 letters of a name."""
    with monkeypatch.context() as m:
        m.setattr(away, "open", lambda path: io.StringIO(name[:15] + "\n"), raising=False)
        m.setattr(away.os, "listdir", lambda path: ["4711", "uptime"])
        m.setattr(away.os, "stat", lambda path: SimpleNamespace(st_uid=os.getuid() if uid is None else uid))
        return away.locker()


@pytest.mark.parametrize("name", [".swaylock-wrapped", ".gtklock-wrapped", ".kscreenlocker_greet-wrapped", "swaylock", "kscreenlocker_greet"])
def test_a_locker_with_a_wrapper(monkeypatch, name):
    assert seen(monkeypatch, name)
    assert not seen(monkeypatch, name, uid=os.getuid() + 1)         # somebody else's


@pytest.mark.parametrize("name", [".terminal-wrapped", "swaylock-helper", ".swaylock"])
def test_other_programs_lock_nothing(monkeypatch, name):
    assert not seen(monkeypatch, name)
