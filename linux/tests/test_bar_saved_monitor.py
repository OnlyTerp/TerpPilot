from types import SimpleNamespace

import pytest

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.services.store import fitted
from terp.ui import bar


@pytest.mark.parametrize("last", [[], {}, "Secondary"])
def test_unusable_saved_monitor_falls_back_to_primary(monkeypatch, last):
    monkeypatch.setattr(bar.look, "KIND", "layer")
    displays = {"Primary": SimpleNamespace(is_primary=lambda: True),
                "Secondary": SimpleNamespace(is_primary=lambda: False)}
    view = bar.Bar.__new__(bar.Bar)
    view._monitors = lambda: displays
    spot = dict(x=15, y=10, side=1, top=False)
    view.host = {"spots": fitted("spots", {"last": last, "Primary": spot})}
    expected = "Secondary" if last == "Secondary" else "Primary"
    assert view._where() == (expected, displays[expected], {} if expected == "Secondary" else spot)
