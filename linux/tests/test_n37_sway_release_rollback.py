import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import hotkeys as h
from terp.core import Trouble


def test_swaykeys_rolls_back_press_bind_when_release_fails(monkeypatch):
    said = []
    k = h.SwayKeys(lambda name, down: None)
    k.proc = object()

    def fake_say(cmd):
        said.append(cmd)
        return not cmd.startswith("bindsym --release ")

    monkeypatch.setattr(k, "_say", fake_say)
    with pytest.raises(Trouble, match="Sway"):
        k.bind("talk", "ctrl+alt+l")
    assert "unbindsym --no-repeat Ctrl+Mod1+l" in said
    assert not k.bound


def test_swaykeys_keeps_existing_bind_if_same_key_release_rebind_fails(monkeypatch):
    said = []
    k = h.SwayKeys(lambda name, down: None)
    k.proc = object()
    k.bound["talk"] = "Ctrl+Mod1+l"

    def fake_say(cmd):
        said.append(cmd)
        return not cmd.startswith("bindsym --release ")

    monkeypatch.setattr(k, "_say", fake_say)
    with pytest.raises(Trouble, match="Sway"):
        k.bind("talk", "ctrl+alt+l")
    assert "unbindsym --no-repeat Ctrl+Mod1+l" not in said
    assert k.bound["talk"] == "Ctrl+Mod1+l"
