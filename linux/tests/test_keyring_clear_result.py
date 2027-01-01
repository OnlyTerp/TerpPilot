import pytest

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import core
from terp.brains import keys


@pytest.mark.parametrize("result", [None, (1, "example diagnostic")])
def test_key_removal_reports_unconfirmed_clear(monkeypatch, result):
    monkeypatch.setattr(keys.program, "find", lambda _: "secret-tool")
    monkeypatch.setattr(keys.program, "once", lambda *args: result)
    with pytest.raises(core.Down) as failure:
        keys.key_drop("EXAMPLE_NAME")
    assert "diagnostic" not in str(failure.value)


def test_clear_without_keyring_is_not_reported_as_success(monkeypatch):
    monkeypatch.setattr(keys.program, "find", lambda _: None)
    with pytest.raises(core.Down):
        keys.key_drop("EXAMPLE_NAME")
