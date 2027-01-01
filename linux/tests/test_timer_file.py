"""One timer that was broken by hand does not cost the others."""
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.services.store import Store  # noqa: E402
from terp.services.timers import Clock, Timers  # noqa: E402


class Later:
    def works(self):
        return True

    def set(self, at):
        pass


BROKEN = [dict(id="x", what=""), dict(id="x", what="", kind=5), dict(id="x", what="", kind="timer", boot="here"), dict(id="x", what="", kind="timer", boot="here", up="soon")]


@pytest.fixture
def timers(tmp_path, monkeypatch):
    monkeypatch.setattr(Clock, "boot", lambda self: "here")
    made = []

    def make(broken, left):
        now = time.time()
        tea = dict(id="t", what="tea", kind="timer", made=now, at=now + left, boot="here", up=Clock().up() + left)
        Store(tmp_path).save("timers", {"timers": [{"at": now + 500, **broken}, tea], "rung": []})
        made.append(Timers(Store(tmp_path), later=Later()))
        return made[-1]
    yield make
    for t in made:
        t.close()


@pytest.mark.parametrize("broken", BROKEN)
def test_the_other_one_is_told_and_rings(timers, broken):
    t = timers(broken, 60)
    assert [x["id"] for x in t.all()] == ["t"]
    assert "tea" in t.facts() and "tea" in t.told()
    t = timers(broken, -1)
    assert [r.timer["id"] for r in t.due()] == ["t"]


@pytest.mark.parametrize("broken", BROKEN)
def test_the_other_one_can_be_cancelled(timers, broken):
    t = timers(broken, 60)
    assert t.cancel("tea") == "" and t.all() == []


def test_a_timer_from_before_a_restart_needs_no_count(timers):
    assert {x["id"] for x in timers(dict(id="old", what="rice", kind="timer"), 60).all()} == {"old", "t"}
