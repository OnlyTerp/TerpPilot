"""Clock times around noon and midnight."""
import datetime as dt
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import when  # noqa: E402

NOW = dt.datetime(2026, 12, 30, 8, 0)


@pytest.mark.parametrize("said, at", [
    ("ten to 12 pm", "11:50"), ("quarter to twelve pm", "11:45"), ("five minutes before 12 pm", "11:55"), ("ten to one pm", "12:50"), ("ten past 12 pm", "12:10"), ("ten to one am", "00:50"), ("ten to 11 pm", "22:50"),
    ("quarter to twelve at night", "23:45"), ("quarter to twelve in the morning", "11:45"), ("ten to noon", "11:50"), ("ten to midnight", "23:50")])
def test_minutes_before_an_hour_with_its_half_of_the_day(said, at):
    assert when.asked(f"remind me at {said} to call mom", NOW)["at"] == at


def test_every_day_before_noon():
    assert when.asked("remind me every day at a quarter to 12 pm to eat", NOW)["at"] == "11:45"


def test_before_midnight_is_left_to_the_brain():
    assert when.asked("remind me tomorrow at quarter to 12 am to call mom", NOW) is None
