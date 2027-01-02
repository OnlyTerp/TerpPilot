"""A repeating minute/hour timer firing in due()'s 0.02s early window must advance one full interval."""
import sys
from datetime import timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.services.store import Store
from terp.services.timers import Clock, Later, Timers


class _FakeClock(Clock):
    def __init__(self, t: float = 1_700_000_000.0):
        self.t = t
        self.u = 100.0

    def now(self) -> float:
        return self.t

    def up(self) -> float:
        return self.u

    def boot(self) -> str:
        return "boot-1"

    def zone(self):
        return timezone.utc


def test_repeating_minute_timer_advances_when_triggered_early(tmp_path):
    clock = _FakeClock()
    later = Later(tmp_path, run=lambda _args: (1, ""))
    timers = Timers(Store(tmp_path), clock=clock, later=later)
    timers.set({"every": "5 minutes", "for": "stretch"})
    first_at = timers.all()[0]["at"]

    # Fire inside due()'s 0.02s early window (now = first_at - 0.01).
    clock.t += 300.0 - 0.01
    clock.u += 300.0 - 0.01
    rung_first = timers.due()
    assert len(rung_first) == 1
    assert timers.all()[0]["at"] == first_at + 300.0

    # Advancing to the exact scheduled time must NOT ring a second time.
    clock.t += 0.01
    clock.u += 0.01
    assert timers.due() == []


def test_repeating_minute_timer_still_skips_missed_intervals(tmp_path):
    clock = _FakeClock()
    later = Later(tmp_path, run=lambda _args: (1, ""))
    timers = Timers(Store(tmp_path), clock=clock, later=later)
    timers.set({"every": "5 minutes", "for": "hydrate"})
    first_at = timers.all()[0]["at"]

    # Skip two full intervals plus 10 seconds.
    clock.t += 910.0
    clock.u += 910.0
    rung = timers.due()
    assert len(rung) == 1
    assert timers.all()[0]["at"] == first_at + 900.0
