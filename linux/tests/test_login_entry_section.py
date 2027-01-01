import pytest

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import login


@pytest.mark.parametrize("main, action", [("Exec=editor", "X-TerpPilot=yes"), ("X-TerpPilot=yes", "Exec=editor")])
def test_action_cannot_supply_the_main_entry_fields(tmp_path, monkeypatch, main, action):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    path = login.file()
    path.parent.mkdir()
    text = f"[Desktop Entry]\n{main}\n[Desktop Action Other]\n{action}\n"
    path.write_text(text)
    assert not login.is_on()
    login.set_on(False)
    assert path.read_text() == text


def test_quiet_only_changes_the_main_launch(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setattr(login, "PACKAGED", tmp_path / "sys")
    menu = login.menu()
    menu.parent.mkdir()
    action = "[Desktop Action Settings]\nExec=terppilot settings\n"
    menu.write_text("[Desktop Entry]\nExec=terppilot\nX-TerpPilot=yes\n" + action)
    login.set_on(True)
    assert login.is_on()
    assert login.file().read_text().endswith(action)
