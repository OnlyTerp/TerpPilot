"""aloud.month_first must treat unpadded day-first locale formats (e.g. %-d/%-m/%Y) as day-first."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.voice import aloud


@pytest.mark.parametrize(
    "fmt, expected",
    [
        ("%m/%d/%Y", True),
        ("%-m/%-d/%Y", True),
        ("%_m/%_d/%Y", True),
        ("%d/%m/%Y", False),
        ("%-d/%-m/%Y", False),
        ("%-d.%-m.%Y", False),
        ("%Y-%m-%d", False),
    ],
)
def test_month_first_handles_unpadded_day_and_month_formats(monkeypatch, fmt, expected):
    monkeypatch.setattr(aloud.locale, "nl_langinfo", lambda code: fmt)
    assert aloud.month_first() is expected


def test_spoken_date_uses_day_first_for_unpadded_day_locale(monkeypatch):
    monkeypatch.setattr(aloud.locale, "nl_langinfo", lambda code: "%-d/%-m/%Y")
    assert aloud.spoken("Due on 1/2/2026.") == "Due on February 1, 2026."
