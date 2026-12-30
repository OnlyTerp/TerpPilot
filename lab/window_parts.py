"""Independent desktop cases. Without an explicit part the original list runs in order."""
import sys
import time

PARTS = {"right": 4, "chat": 4, "mailweb": 3}


def cases(name, rows, args=None):
    args = sys.argv[1:] if args is None else args
    selected = [a for a in args if a.startswith("--part=")]
    if not selected: return rows
    arg, = selected
    index, count = int(arg.split("=")[1]), PARTS[name]
    if not 0 <= index < count <= len(rows): raise ValueError(f"bad part for {name}: {arg}")
    # Interleave the slow negative cases and the quick successes, keeping related
    # actions and all their timing checks in the same case.
    return rows[index::count]


def ready(probe, timeout=8):
    """Wait for positive evidence of this navigation, never just an old page being loaded."""
    end = time.monotonic() + timeout
    while not probe():
        if time.monotonic() >= end: raise TimeoutError("practice page did not become ready")
        time.sleep(.05)
