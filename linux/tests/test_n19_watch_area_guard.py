"""One-time watches must guard area reads with current() and try/except in Watch.look()."""
import pytest
from fake import FakeScreen, row

from terp.core import Trouble
from terp.watch import Watch


def test_one_time_shows_watch_handles_private_area_read_without_crashing():
    s = FakeScreen([row(1, "area", "Log", "starting")])
    w = Watch(s, shows="Build complete")

    def fail_private(r):
        s.private_now = True
        raise Trouble("that is private, so I stay out of it")

    s.whole = fail_private
    kind, msg = w.look()
    assert kind == "lost" and "private" in msg


def test_one_time_gone_watch_handles_closed_area_read_without_crashing():
    s = FakeScreen([row(1, "area", "Log", "Building...")])
    w = Watch(s, gone="Building")
    s.whole = lambda r: (_ for _ in ()).throw(Trouble("window gone"))
    assert [w.look()[0] for _ in range(5)] == ["nothing"] * 4 + ["lost"]


@pytest.mark.parametrize("mode", ["shows", "gone"])
def test_one_time_watch_checks_current_before_reading_area_on_lock(mode):
    initial = "Building" if mode == "gone" else "Starting"
    s = FakeScreen([row(1, "area", "Log", initial), row(2, "area", "More", initial)])
    w = Watch(s, shows="Done") if mode == "shows" else Watch(s, gone="Building")
    w.sure = 1

    locked = False
    whole_reads = 0

    def whole(r):
        nonlocal locked, whole_reads
        whole_reads += 1
        if r.id == 1:
            locked = True
            return "Still running" if mode == "shows" else "Finished"
        return "Done" if mode == "shows" else "Finished"

    s.whole = whole
    assert w.look(lambda: not locked) == ("nothing", "")
    assert whole_reads == 1 and w.sure == 0


def test_partial_gone_watch_checks_current_in_open():
    s = FakeScreen([row(1, "area", "Log", "Building"), row(2, "area", "More", "Building")])
    w = Watch(s, gone="Building")
    s.partial = True
    w.sure = 1

    locked = False
    whole_reads = 0

    def whole(r):
        nonlocal locked, whole_reads
        whole_reads += 1
        locked = True
        return "Finished"

    s.whole = whole
    assert w.look(lambda: not locked) == ("nothing", "")
    assert whole_reads == 1 and w.sure == 0
