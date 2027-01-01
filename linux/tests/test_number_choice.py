"""A control gets one number, however large the card around it is."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import numbers  # noqa: E402
from terp.core import Rect, Row  # noqa: E402


@pytest.mark.parametrize("top", [110, 200, 290, 370])
def test_a_link_in_a_tall_card_of_the_same_name(top):
    card, link = Row(1, "link", "Read the story", frame=Rect(100, 100, 400, 300)), Row(2, "link", "Read the story", frame=Rect(110, top, 120, 20))
    assert [r.id for r in numbers.choose([card, link])] == [2]


def test_what_is_something_else_keeps_its_number():
    card = Row(1, "link", "Read the story", frame=Rect(100, 100, 400, 300))
    other, below = Row(2, "button", "Save", frame=Rect(110, 370, 120, 20)), Row(3, "link", "Read the story", frame=Rect(110, 420, 120, 20))
    assert [r.id for r in numbers.choose([card, other, below])] == [1, 2, 3]
