"""All apps at once, kept warm: for programs that stay open and ask often.

    hub = Hub()
    hub.list()                      # [{"app", "ok", "why", "rows"}], every app asked at the same time
    hub["codex"].send(conv, ...)     # the one adapter per app, with its connection already open
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as Late, wait as wait_for
from threading import Lock
from typing import Dict, List, Optional
from weakref import WeakKeyDictionary

from .core import Adapter, ConnectError, app_names, canonical_app, get_adapter


def plain(e: Exception) -> str:
    """The reason without the app's name in front, which the caller shows anyway."""
    text = str(e) or e.__class__.__name__
    head, sep, rest = text.partition(": ")
    return rest if sep and head in app_names() else text


class _Ticket:
    """The watch owns a ticket. Only the hub keeps its reply."""
    def __init__(self, name: str):
        self.name = name


class Hub:
    def __init__(self, adapters: Optional[Dict[str, Adapter]] = None):
        self.apps = adapters or {n: get_adapter(n) for n in app_names()}
        self._pool = ThreadPoolExecutor(2 * len(self.apps), thread_name_prefix="agents")
        self._asking: dict = {}
        self._lock = Lock()
        self._late: WeakKeyDictionary = WeakKeyDictionary()

    def __getitem__(self, app: str) -> Adapter:
        return self.apps[app if app in self.apps else canonical_app(app)]

    def _request(self, name, limit, pending):
        """Keep one read per app. Only its watch can collect a late reply.
        Keep the ticket opaque. A standing order holds no rows or messages."""
        with self._lock:
            ticket = pending.get(name) if pending is not None else None
            if ticket is not None and ticket.name == name and ticket in self._late:
                return ticket, self._late[ticket]
            current = self._asking.get(name)
            if current and not current.done():
                # A different call started this read. Wait for the adapter,
                # never use that result to choose a new target.
                return None, current
            job = self._pool.submit(self.apps[name].list, limit)
            self._asking[name] = job
            return _Ticket(name), job

    def _newer(self, name, job):
        # A successful fresh check (including of only one app) supersedes
        # earlier replies. A timeout must not erase an unseen change.
        with self._lock:
            if self._asking.get(name) is job:
                for ticket in self._late:
                    if ticket.name == name:
                        self._late[ticket] = job

    def list(self, limit: int = 60, wait: float = 6.0, only: Optional[List[str]] = None,
             pending: Optional[dict] = None) -> List[dict]:
        """One slow or closed app never holds up or breaks the others."""
        names = [n if n in self.apps else canonical_app(n) for n in only] if only else list(self.apps)
        end, out = time.monotonic() + wait, []
        jobs = {n: self._request(n, limit, pending) for n in dict.fromkeys(names)}
        for n, (ticket, job) in jobs.items():
            if pending is not None:
                pending.pop(n, None)
            try:
                if ticket is None:
                    # Wait for the adapter to be free, never past the common
                    # deadline. Do not queue an abandoned request behind it.
                    wait_for([job], timeout=max(0.0, end - time.monotonic()))
                    if not job.done() or time.monotonic() >= end:
                        raise Late
                    ticket, job = self._request(n, limit, pending)
                    if ticket is None:
                        raise Late
                # Keep a ticket only if the reply is unfinished. An adapter
                # can itself raise TimeoutError and needs a new read next time.
                if not job.done():
                    done, _ = wait_for([job], timeout=max(0.0, end - time.monotonic()))
                    if not done:
                        if pending is not None:
                            with self._lock:
                                self._late[ticket] = job
                                pending[n] = ticket
                        raise Late
                rows = job.result()
                self._newer(n, job)
                out.append({"app": n, "ok": True, "why": "", "rows": rows})
            except Late:
                out.append({"app": n, "ok": False, "why": "it did not answer in time", "rows": []})
            except ConnectError as e:
                self._newer(n, job)     # a lost grant also supersedes its old reply
                out.append({"app": n, "ok": False, "why": plain(e), "rows": []})
            except Exception as e:                  # an update of the app changed something under us
                out.append({"app": n, "ok": False, "why": f"it answered in a way I do not know ({e.__class__.__name__})", "rows": []})
        return out

    def warm(self) -> None:
        """Open every connection, so the first real question does not pay for it."""
        self._pool.submit(self.list)

    def close(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)
        for a in self.apps.values():
            a.close()
