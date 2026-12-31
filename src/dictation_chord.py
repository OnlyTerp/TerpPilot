"""Two keys of one family: the plain one only ever writes, and the same with one more key held is an order.

    Ctrl+Alt+D            dictation. Every word is text, "delete everything" too: nothing is opened, pressed, sent or run
    Ctrl+Alt+Shift+D      an order. The words go to the planner, with what is on the screen

Held, either listens until it is let go. Tapped, it goes on until the next tap. Escape throws away what was said, also what is still being read.

Which of the two it is, is settled when the key goes down, and stays with that recording (Session). Shift pressed in the middle, the other key pressed next, or words that are read
seconds later change nothing: the words are asked for by their session and never by what the keys are doing now.

This decides only. Whoever registers the keys also asks dictate.altgr(), because Ctrl+Alt+D is a letter on some keyboards.
"""
import re
import threading
import time
from dataclasses import dataclass

import dictate

BASE, ACTION = "Ctrl+Alt+D", "Ctrl+Alt+Shift+D"
TAKEN = "Ctrl+Alt+L", "Ctrl+Alt+K"              # a call, and typing: see app.py
TAP = .35                       # seconds. Shorter is a tap, as in app.key_held
AGAIN = 1.5                     # Windows repeats a held key within a second. A press this long after the last one is a new one, and the letting go in between got lost
DICTATION, AGENT = "dictation", "agent"
MARKS = re.compile(r"[\x00-\x1f\x7f\x85\u2028\u2029]+")


class ChordConflict(ValueError):
    """These two keys cannot be used together. Says why."""


def validate(base=BASE, action=ACTION, taken=TAKEN):
    """The two as dictate.combo() gives them, or ChordConflict."""
    keys = []
    for name in (base, action):
        if not (key := dictate.combo(name)):
            raise ChordConflict(f"{name or 'An empty key'} cannot be a shortcut")
        keys.append(key)
    (mods, code), (more, other) = keys
    if keys[0] == keys[1]:
        raise ChordConflict(f"{base} and {action} are the same keys")
    if code != other:
        raise ChordConflict(f"{base} and {action} have to end with the same key")
    if mods & more != mods:                     # the order has to be the one that takes more: too few keys may write something, but never do something
        raise ChordConflict(f"{action} has to be {base} with one more key held")
    for name in taken:
        if (key := dictate.combo(name)) in keys:
            raise ChordConflict(f"{(base, action)[keys.index(key)]} is taken already")
    return tuple(keys)


@dataclass(frozen=True)
class Session:
    """One recording. Its mode never changes."""
    id: int
    mode: str


@dataclass(frozen=True)
class Route:
    """Where words go: "dictate_text", "agent_action", or "dropped" after Escape."""
    kind: str
    text: str = ""
    allow_actions: bool = False
    include_screen: bool = False


class ChordStateMachine:
    """down(), up() and escape() come from the keys, route() and deliver() from the ears, on any thread."""

    def __init__(self, base=BASE, action=ACTION, taken=TAKEN, clock=time.monotonic):
        self.base, self.action = validate(base, action, taken)
        self.clock, self.lock = clock, threading.Lock()
        self.session, self.latched = None, False        # what is being recorded, and whether it goes on without the key
        self.pressed, self.since, self.latest = None, 0.0, 0.0          # the chord that is physically down, since when, and when it last said so
        self.count, self.thrown = 0, 0                  # sessions so far, and the last one that Escape took

    @property
    def mode(self):
        """What is being recorded: "dictation", "agent" or ""."""
        s = self.session
        return s.mode if s else ""

    def down(self, keys):
        """One of the two went down: (what is held with it, the key), as from dictate.combo. Gives the session that begins, or None."""
        if keys not in (self.base, self.action):
            return None
        now = self.clock()
        with self.lock:
            if self.pressed:
                lost = keys == self.pressed and now - self.latest > AGAIN
                if keys == self.pressed:
                    self.latest = now
                if not lost:                    # it repeats, or Shift came or went while it is held: that is not another press
                    return None
            self.pressed, self.since, self.latest = keys, now, now
            was, self.session, self.latched = self.session, None, False
            mode = AGENT if keys == self.action else DICTATION
            if was and was.mode == mode:        # the second tap
                return None
            self.count += 1
            self.session = Session(self.count, mode)
            return self.session

    def up(self):
        """The key was let go, whichever of the others still are. Gives the session that is over with that, or None."""
        with self.lock:
            if not self.pressed:
                return None
            self.pressed = None
            if not self.session or self.latched:
                return None
            if self.clock() - self.since <= TAP:
                self.latched = True
                return None
            over, self.session = self.session, None
            return over

    def escape(self):
        """Nothing that was said so far counts, also not what is still being read. A key that is still down starts nothing new. True if something was being recorded."""
        with self.lock:
            was, self.session, self.latched, self.thrown = self.session, None, False, self.count
            return bool(was)

    def route(self, session, text):
        """Where these words of this session go."""
        if session.id <= self.thrown:
            return Route("dropped")
        if session.mode == AGENT:
            return Route("agent_action", text, allow_actions=True, include_screen=True)
        return Route("dictate_text", MARKS.sub(" ", text))          # every word as it is. A line end would be Enter, and that sends a message or runs a line

    def deliver(self, session, text, write, act, look):
        """write(text) for dictation, act(text, look()) for an order. The screen is only looked at for an order."""
        way = self.route(session, text)
        if way.kind == "dictate_text":
            write(way.text)
        elif way.kind == "agent_action":
            screen = look()
            way = self.route(session, text)     # Escape may have come while it looked
            if way.allow_actions:
                act(way.text, screen)
        return way
