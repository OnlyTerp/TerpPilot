"""A routine whose own name begins with "my" or "the" starts when the user asks for it."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.services.routines import Routines  # noqa: E402
from terp.services.store import Store  # noqa: E402


@pytest.fixture
def routines(tmp_path):
    r = Routines(Store(tmp_path))
    r.add("my day", ["Open Calendar"])
    return r


@pytest.mark.parametrize("said", ["my day", "Start my day", "please run my day", "Start my day routine please"])
def test_found_by_its_whole_name(routines, said):
    assert routines.find(said).name == "my day"


def test_named_by_another_routine(routines):
    routines.add("morning", ["Start my day", "Open Mail"])
    assert routines.expand("morning") == ["Open Calendar", "Open Mail"]


def test_the_fuller_name_wins(routines):
    routines.add("day", ["Open Clock"])
    assert routines.find("start my day").name == "my day" and routines.find("start the day").name == "day"


def test_my_in_front_of_another_name(routines):
    routines.add("stream mode", ["Open OBS"])
    assert routines.find("start my stream mode").name == "stream mode" and routines.find("start my week") is None
