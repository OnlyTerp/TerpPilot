"""Regression tests for contradictory night + afternoon/noon PM times in when.py."""
import datetime as dt
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from terp import when

NOW = dt.datetime(2026, 5, 1, 10, 0)


@pytest.mark.parametrize("phrase", [
    "remind me tonight at 12 pm to call mom",
    "remind me tonight at 1 pm to call mom",
    "remind me tonight at 2 pm to call mom",
    "remind me tonight at 4 pm to call mom",
    "remind me tomorrow night at 2 pm to call mom",
    "remind me tomorrow night at 12 pm to lock up",
    "wake me tomorrow night at 2 pm",
    "remind me every night at 2 pm to stretch",
])
def test_night_with_early_pm_is_rejected_not_converted_to_am(phrase):
    assert when.asked(phrase, NOW) is None


def test_valid_night_times_still_work():
    assert when.asked("remind me tonight at 9 pm to call mom", NOW) == {
        "at": "21:00",
        "on": "2026-05-01",
        "for": "to call mom",
    }
    assert when.asked("remind me tonight at 1 am to lock up", NOW) == {
        "at": "01:00",
        "on": "2026-05-02",
        "for": "to lock up",
    }
    assert when.asked("remind me tonight at 12 am to lock up", NOW) == {
        "at": "00:00",
        "on": "2026-05-02",
        "for": "to lock up",
    }
    assert when.asked("remind me tonight at 2 to lock up", NOW) == {
        "at": "02:00",
        "on": "2026-05-02",
        "for": "to lock up",
    }
