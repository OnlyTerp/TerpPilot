"""Regression tests for alarm prefix modifiers dropped when an explicit label is given."""
import datetime as dt
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from terp import when

MORNING = dt.datetime(2026, 5, 1, 10, 0)
AFTERNOON = dt.datetime(2026, 5, 1, 14, 0)


@pytest.mark.parametrize("phrase", [
    "set a weekly alarm for 7 called pills",
    "set a monthly alarm for 8 called rent",
    "set a yearly alarm for 9 called taxes",
    "set an hourly alarm for 7",
    "set an hourly alarm for 7 called stretch",
])
def test_recurrence_prefix_not_silently_dropped_into_one_time_alarm(phrase):
    assert when.asked(phrase, MORNING) is None


def test_morning_and_evening_prefix_checked_even_with_label():
    # At 14:00, bare "for 7" resolves to 19:00, which contradicts "morning".
    assert when.asked("set a morning alarm for 7 called gym", AFTERNOON) is None
    # At 10:00, bare "for 7" resolves to tomorrow 07:00, which contradicts "evening" and "nightly".
    assert when.asked("set an evening alarm for 7 called gym", MORNING) is None
    assert when.asked("set a nightly alarm for 10 called pills", MORNING) is None


def test_consistent_prefix_with_label_still_succeeds():
    assert when.asked("set a morning alarm for 7 called gym", MORNING) == {
        "at": "07:00",
        "on": "2026-05-02",
        "alarm": True,
        "for": "gym",
    }
    assert when.asked("set an evening alarm for 7 called gym", AFTERNOON) == {
        "at": "19:00",
        "on": "2026-05-01",
        "alarm": True,
        "for": "gym",
    }
    assert when.asked("set a daily alarm for 7 called pills", MORNING) == {
        "at": "07:00",
        "days": [0, 1, 2, 3, 4, 5, 6],
        "alarm": True,
        "for": "pills",
    }
