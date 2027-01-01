"""Without a day, "after midnight" is the midnight that comes next, not the one this morning began with: python lab/agenda_midnight_test.py"""
import sys
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src")); sys.stdout.reconfigure(encoding="utf-8")
from agenda import span

CASES = [        # what it is, what he says, when on Wednesday, December 23, from when to when
    ("the midnight that comes next", "after midnight", (10, 0), "Thu 00:00 - Fri 00:00"),
    ("the midnight that comes next", "after midnight", (23, 30), "Thu 00:00 - Fri 00:00"),
    ("the midnight that comes next", "from midnight", (10, 0), "Thu 00:00 - Fri 00:00"),
    ("in the night it is the one just past", "after midnight", (0, 30), "Wed 00:30 - Thu 00:00"),
    ("the whole of tomorrow", "tomorrow from midnight", (10, 0), "Thu 00:00 - Fri 00:00"),
    ("the night he names", "tonight after midnight", (10, 0), "Thu 00:00 - Thu 04:00"),
    ("the night he names", "tonight after midnight", (23, 30), "Thu 00:00 - Thu 04:00"),
    ("the day he names", "after midnight on friday", (10, 0), "Fri 00:00 - Sat 00:00"),
    ("noon stays today", "after noon", (10, 0), "Wed 12:00 - Thu 00:00"),
    ("noon stays today", "after noon", (23, 30), "Wed 23:30 - Thu 00:00"),
]


def main():
    bad = 0
    for name, said, at, want in CASES:
        s = span(said, datetime(2026, 12, 23, *at))
        got = s and f"{s.since:%a %H:%M} - {s.until:%a %H:%M}"
        bad += got != want
        print("PASS" if got == want else "FAIL", f"{name}: {said!r} at {at[0]}:{at[1]:02}", "" if got == want else f"| {got}, not {want}")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
