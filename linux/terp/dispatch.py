"""What may leave for the windows, weighed against what is still coming in from the user.

A correction or a "stop" takes a moment to travel: the microphone or the keyboard hands it to the loop's queue, and the
loop reads it there. In that moment a job can be one step away from pressing Save, Send or Delete, and before this
module nothing stood between the press and the wire. So every word of the user that goes on the queue leaves a ticket
here until the loop has read it, and every strict effect (a press, a key that can commit, a click) is let out only
inside the one lock that also holds the tickets: the check and the handoff are a single act, so a word that arrived
first always wins. Filling in text may go on while unrelated words are read; nothing may leave at all for a job that
was stopped, corrected or ended, or while TerpPilot is closing.

    arrive(enqueue, fn, ...)    input on its way to the loop leaves a ticket until it is read there
    revoke(job) / ended(job)    a stopped job's writes are turned away; an ended one's entry is let go
    working(owner, job, admission)  the worker thread of one job runs in this context
    submit(send, ...)           a strict effect leaves through here, or not at all
    fill(send, ...)             writing in a box leaves through here: it never waits, but a stopped job writes nothing

Anywhere but in a job's worker thread both pass what they are given straight on, so nothing else changes.
"""
from __future__ import annotations

import contextvars
import threading
import time
from contextlib import contextmanager
from typing import Any, Callable

from .core import Halt, Unsent

WAIT = 1.5      # seconds: a strict effect waits at most so long for fresh words to be read, then it counts as not sent

# (assistant, job, admission) of the job whose worker this thread is; nothing anywhere else
_worker: contextvars.ContextVar = contextvars.ContextVar("terp_dispatch", default=None)


@contextmanager
def working(owner: Any, job: Any, admission: "Admission"):
    """One job's worker thread answers for everything strict that it emits."""
    token = _worker.set((owner, job, admission))
    try:
        yield
    finally:
        _worker.reset(token)


def enter(owner: Any, job: Any, admission: "Admission") -> None:
    """This thread is the worker of this job for as long as it runs. For a thread that ends with the job, so nothing is given back."""
    _worker.set((owner, job, admission))


class Admission:
    """The unread input and the revoked jobs of one assistant, under the one lock that also lets effects out."""

    def __init__(self) -> None:
        self._cond = threading.Condition()
        self.tickets: set = set()       # one for each piece of the user's input that the loop has not read yet
        self.revoked: set = set()       # jobs that were stopped or corrected: nothing leaves for them any more

    def arrive(self, enqueue: Callable, fn: Callable, *args: Any, **kw: Any) -> None:
        """A piece of the user's input goes on the loop's line. Until the loop has read it, strict writes wait for it."""
        ticket = object()
        with self._cond:
            self.tickets.add(ticket)

        def read() -> None:
            try:
                fn(*args, **kw)
            finally:
                with self._cond:
                    self.tickets.discard(ticket)
                    self._cond.notify_all()
        enqueue(read)

    def revoke(self, job: Any) -> None:
        """This job was stopped or corrected. Its writes are turned away from here on, wherever they are caught."""
        if job is None:
            return
        with self._cond:
            self.revoked.add(job)
            self._cond.notify_all()

    def ended(self, job: Any) -> None:
        """The worker of this job has written its last, so the entry is let go. Jobs are few, but none stays for ever."""
        with self._cond:
            self.revoked.discard(job)


def _stayed(owner: Any, job: Any, admission: Admission) -> bool:
    """The job this serves is still the one that runs, and nobody said stop."""
    if job in admission.revoked or owner.job is not job or owner.halting or owner.closing:
        return False
    p = getattr(owner.parts, "pilot", None)
    if p is not None and getattr(p, "halted", False):
        return False
    return True


def _admit(filling: bool, send: Callable, *args: Any, **kw: Any) -> Any:
    ctx = _worker.get()
    if ctx is None:                     # no job answers for this thread: nothing changes for it
        return send(*args, **kw)
    owner, job, admission = ctx
    end = time.monotonic() + WAIT
    with admission._cond:
        while True:
            if not _stayed(owner, job, admission):
                raise Halt()
            if filling or not admission.tickets:
                break
            left = end - time.monotonic()
            if left <= 0:
                raise Unsent("it was not sent, because new words of the user were still being read. "
                             "Look at what is there now, and decide again")
            admission._cond.wait(min(left, .05))
        return send(*args, **kw)        # the check and the handoff are one act: a word that arrived first always wins


def submit(send: Callable, *args: Any, **kw: Any) -> Any:
    """A strict effect: a press, a click, a key. It waits for fresh words to be read, and it never leaves for a stopped job."""
    return _admit(False, send, *args, **kw)


def fill(send: Callable, *args: Any, **kw: Any) -> Any:
    """Writing in a box: it may go on while unrelated words are read, but a stopped job writes nothing."""
    return _admit(True, send, *args, **kw)
