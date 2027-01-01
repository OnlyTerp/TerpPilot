"""Waiting for one thing in one or several places, without asking a model meanwhile.

A place is a name and a function that reads it: {"build": read_terminal, "download": lambda: "C:/Users/you/Downloads/a.zip"}. Only the condition ends the wait, a deadline, or a stop.
New rows, a clock or whatever else changes there wakes nobody. When it holds or the time is up, every place is read once more, so that whoever goes on sees them all as they are.

The places are read on a hand of letgo.py: a program that does not answer holds up neither a stop nor the deadline nor the other places.
"""
import os
import re
import stat
import threading
import time
from dataclasses import dataclass, field

import door
import letgo

KINDS = ("text_shown", "text_gone", "file_stable", "predicate")


@dataclass(frozen=True)
class ConditionSpec:
    """text_shown: these words stand in one of the places, as whole words and in capitals or not. text_gone: they stand in none of them, and all could be read.
    file_stable: a place names a file that has something in it and did not change for stable_ms. predicate: its answer for what one of the places says is true.
    places: the names of those that count, or nothing for all of them."""
    kind: str
    text: str = ""
    places: tuple = ()
    stable_ms: float = 1000
    predicate: object = None

    def __post_init__(self):
        if self.kind not in KINDS:
            raise ValueError(f"unknown condition {self.kind!r}. There are: {', '.join(KINDS)}")
        if self.kind.startswith("text") and not self.text.strip():
            raise ValueError(f"{self.kind} needs a text")
        if self.kind == "predicate" and not callable(self.predicate):
            raise ValueError("predicate needs a function")
        object.__setattr__(self, "places", (self.places,) if isinstance(self.places, str) else tuple(self.places))


@dataclass(frozen=True)
class WaitOutcome:
    """Exactly one of matched, timed_out and stopped is true. final_sweep: {place: what it says}, and errors: {place: why it says nothing}. After a stop nothing is read any more."""
    matched: bool
    timed_out: bool
    stopped: bool
    place: str | None
    elapsed_ms: float
    final_sweep: dict = field(default_factory=dict)
    errors: dict = field(default_factory=dict)


class _Stop(Exception):
    pass


def _stamp(path):
    """What changes when a file is written. None while it is not there, empty, or held by the program that writes it."""
    if not path:
        return None
    try:
        at = os.stat(path)
        if not stat.S_ISREG(at.st_mode) or not at.st_size:
            return None
        with open(path, "rb"):
            return at.st_ino, at.st_size, at.st_mtime_ns
    except OSError:
        return None


class _Round:
    """One wait."""

    def __init__(self, spec, places, watched, stop, read_s):
        self.spec, self.places, self.watched, self.stop, self.read_s = spec, places, watched, stop, read_s
        self.still, self.seen, self.hung = {}, None, {}
        text = " ".join(spec.text.split())
        self.words = re.compile((r"(?<!\w)" if re.match(r"\w", text) else "") + r"\s+".join(map(re.escape, text.split())) + (r"(?!\w)" if re.search(r"\w\Z", text) else ""), re.I)

    def look(self, name):
        """(what the place says, what that means for the condition). None for the second: it cannot be told."""
        said = self.places[name]()
        if name not in self.watched:
            return said, None
        if self.spec.kind == "file_stable":
            return said, _stamp(said)
        if self.spec.kind == "predicate":
            return said, bool(self.spec.predicate(said))
        return said, None if said is None else bool(self.words.search(str(said)))

    def read(self, name, until, errors):
        """look() on another thread, until then at the latest. None when nothing came of it, and errors says why."""
        if (hand := self.hung.get(name)) and hand.is_alive():
            errors[name] = "it still does not answer"
            return None
        try:
            with letgo.under(letgo.Watch(lambda: self.stop() or time.monotonic() >= until)):
                return letgo.ask(self.look, name, leave=lambda hand: self.hung.__setitem__(name, hand))
        except letgo.Halt:
            if self.stop():
                raise _Stop from None
            errors[name] = "it did not answer in time"
        except Exception as error:              # whatever a reader of a window can meet: this place says nothing now, and the others go on
            errors[name] = f"{type(error).__name__}: {error}"[:300]
        return None

    def holds(self, name, sign):
        """Does the condition hold in this place alone? Not for text_gone, which needs all of them."""
        if self.spec.kind != "file_stable":
            return sign is True and self.spec.kind != "text_gone"
        now = time.monotonic()
        if sign is None or self.still.get(name, (None,))[0] != sign:
            self.still[name] = sign, now
            return sign is not None and self.spec.stable_ms <= 0
        return now - self.still[name][1] >= self.spec.stable_ms / 1000

    def gone(self, signs):
        """text_gone: every place could be read, and none has it. The place is where it was seen last."""
        self.seen = next((n for n, x in signs.items() if x), self.seen)
        if self.spec.kind == "text_gone" and all(signs.get(n) is False for n in self.watched):
            return self.seen or self.watched[0]
        return None

    def check(self, deadline):
        """The place where the condition holds now, or None."""
        signs = {}
        for name in self.watched:
            now = time.monotonic()
            if now >= deadline:
                return None
            got = self.read(name, min(deadline, now + self.read_s), {})
            if self.stop():
                raise _Stop
            if got:
                signs[name] = got[1]
                if self.holds(name, got[1]):
                    return name
        return self.gone(signs)

    def sweep(self):
        """All places once: (what they say, why some say nothing, where the condition holds)."""
        until, values, errors, signs, place = time.monotonic() + self.read_s, {}, {}, {}, None
        for name in self.places:
            got = self.read(name, until, errors)
            if self.stop():
                raise _Stop
            if got:
                values[name] = got[0]
                if name in self.watched:
                    signs[name] = got[1]
                    place = place or (name if self.holds(name, got[1]) else None)
        return values, errors, place or self.gone(signs)


class ConditionWaiter:
    """places: {name: function without arguments}. read_ms: how long one place may take, and all of them together at the end."""

    def __init__(self, places, poll_ms=200, read_ms=5000):
        if not places:
            raise ValueError("there is no place to watch")
        self.places, self.poll, self.read_s = dict(places), max(poll_ms, 1) / 1000, read_ms / 1000

    def wait(self, spec, timeout_ms, stop_event=None):
        """Waits here, in this thread. It also ends when he stops the request that this thread works for, see letgo.py."""
        watched = spec.places or tuple(self.places)
        if unknown := [n for n in watched if n not in self.places]:
            raise ValueError("no such place: " + ", ".join(map(str, unknown)))
        if not 0 <= timeout_ms < float("inf"):
            raise ValueError("a wait needs a deadline")
        event, request = stop_event or threading.Event(), door.watch()

        def stop():
            return event.is_set() or bool(request) and request.left() is not None
        start = time.monotonic()
        deadline, turn = start + timeout_ms / 1000, _Round(spec, self.places, watched, stop, self.read_s)

        def ended(matched=False, timed_out=False, stopped=False, place=None, **last):
            return WaitOutcome(matched, timed_out, stopped, place, (time.monotonic() - start) * 1000, **last)
        try:
            while True:
                if stop():
                    raise _Stop
                place = turn.check(deadline)
                if place is None and (left := deadline - time.monotonic()) > 0:
                    until = time.monotonic() + min(self.poll, left)
                    while (rest := until - time.monotonic()) > 0 and not stop():
                        event.wait(min(rest, letgo.TICK) if request else rest)
                    continue
                values, errors, late = turn.sweep()          # it can also have come true just now
                place = place or late
                return ended(matched=place is not None, timed_out=place is None, place=place, final_sweep=values, errors=errors)
        except _Stop:
            return ended(stopped=True)
