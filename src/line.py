"""Is the other end still there? Notices that the internet or the model at home went away while a question is open, so the request can wait for it.

Claude Code by itself keeps trying in silence for three minutes and then gives up (measured 2026-12-23). Here it is known after a few seconds,
and the question is asked again as soon as something answers. Nothing is looked up as long as no question is open.
"""
import contextlib
import errno
import os
import re
import socket
import threading
import time

import parts
import whynot
from lease import Lease

QUIET, AGAIN = 2.5, 5             # seconds without a word before somebody looks, and between two looks
BROKEN = re.compile(r"(?i)unable to connect|connection (error|refused|reset|closed|aborted)|ECONN|ETIMEDOUT|ENOTFOUND|EAI_AGAIN|getaddrinfo|socket hang up|fetch failed|error sending request")
STAYS = re.compile(r"(?i)certificate|cert_|unable_to_verify|\bssl error|sign in to network or proxy|proxy authentication")       # the other end is there, and waiting does not help
HOME = ("127.0.0.1", "localhost", "::1")


# Windows reports a new address after reconnecting. Wake only active retry
# loops; a notification is never evidence that a particular provider is up.
WAITING, CHANGE = set(), threading.Lock()


def online(event=None):
    if event is not None:
        event.set()
        return
    with CHANGE:
        for waiting in WAITING:
            waiting.set()


@contextlib.contextmanager
def changes(event):
    with CHANGE:
        WAITING.add(event)
    handle = None
    try:
        if os.name == "nt":
            import ctypes as c
            api = c.WinDLL("iphlpapi")
            callback = c.WINFUNCTYPE(None, c.c_void_p, c.c_void_p, c.c_int)(
                lambda context, row, kind: online(event) if kind == 1 else None)
            token = c.c_void_p()
            if api.NotifyUnicastIpAddressChange(0, callback, None, 0, c.byref(token)) == 0:
                handle = token
        yield
    finally:
        if handle:
            api.CancelMibChangeNotify2(handle)
        with CHANGE:
            WAITING.discard(event)


def reason(error):
    """Only the OS can tell us the network itself is down. A missing name isn't proof."""
    seen = set()
    while error is not None and id(error) not in seen:
        seen.add(id(error))
        if isinstance(error, socket.gaierror):
            return "I couldn't find the provider's address. Check the internet and the server name."
        if isinstance(error, OSError) and error.errno in (errno.ENETDOWN, errno.ENETUNREACH, 10050, 10051):
            return "This PC can't reach the network. Check the internet connection."
        error = error.__cause__ or error.__context__
    return ""


class Down(RuntimeError):
    """The model cannot be used right now. The text is for him."""


class NoReplay(Down):
    """A tool may have run or the retry limit was reached. Reconnecting must not submit this request again."""


class Broke(Down):
    """It stopped in the middle of an answer, and may be there again already. guard() makes an Away of it, so that the request goes on: with what is left of it, never with what ran already."""

    def __init__(self, name, why=""):
        super().__init__(why or f"The connection to {name} broke off in the middle of an answer.")


class Away(Down):
    """Nothing answers there, or something that is not it. That passes, so whoever asked may wait for back()."""

    def __init__(self, where, e=None):
        name, self.host, self.port = where
        name = name if name in whynot.PROGRAM else whynot.called(self.host, self.port)
        super().__init__((str(e) if isinstance(e, Broke) else parts.unsealed(e, name)) or (f"Nothing answers at {name}." if self.host in HOME else f"{name[:1].upper() + name[1:]} cannot be reached."))

    def back(self, wait, enough=lambda: False):
        """Waits until it answers again. Gives up after so many seconds, or as soon as enough() says so."""
        found, over = threading.Event(), threading.Event()

        def look():
            while not over.is_set():
                if reaches(self.host, self.port):
                    return found.set()
                over.wait(1)
        threading.Thread(target=look, daemon=True).start()
        end = time.monotonic() + wait
        while not found.wait(.05) and not enough() and time.monotonic() < end:
            pass
        over.set()
        return found.is_set() and not enough()


blind = False           # he said to try anyway: there is a way out that is not seen from here, so only what Claude or ChatGPT itself says about the connection counts


def sees(ways):
    """Everything runs. If all of it can be seen from here after all, it waits for the internet again as ever. If not, "Try anyway" stays, which is what it is for."""
    global blind
    ways = [w for w in ways if w[1] not in HOME]
    if blind and ways and all(outside(*w[1:], 4) for w in ways):
        blind = False


def reaches(host, port, wait=4, asking=False, errors=None):
    """Looking up a name in vain can take far longer than `wait`, and nothing ends that early, so it happens beside."""
    found, refused = [], []
    if host not in HOME:
        return blind or (outside(host, port, wait) if errors is None else outside(host, port, wait, errors))

    def look():
        for way in dict.fromkeys((parts.door(host, port), (host, port))):       # a proxy that is gone may still stand in Windows' settings
            try:
                socket.create_connection(way, wait).close()
                return found.append(True)
            except ConnectionRefusedError:
                refused.append(True)
            except OSError:
                pass
    t = threading.Thread(target=look, daemon=True)
    t.start()
    here = asking and host in HOME
    t.join(wait * (1 + (host == "localhost" and not asking)) + 2 * here)             # localhost is two addresses, and each takes two seconds to refuse
    return bool(found) or here and not refused          # asking: it has a question of ours. An empty port here refuses, so no word at all means that the model keeps the whole PC busy


def outside(host, port, wait, errors=None):
    """Every way and every address at the same time: an address of the new kind (IPv6) that leads nowhere, or a proxy that is gone, would use up the whole wait before the one that works got its turn."""
    over, there = threading.Event(), threading.Event()

    def each(do, what):
        ts = [threading.Thread(target=do, args=(x,), daemon=True) for x in what]
        [t.start() for t in ts]
        [t.join() for t in ts]

    def knock(at):
        try:
            socket.create_connection(at, wait).close()
            there.set()
            over.set()
        except OSError as e:
            if errors is not None:
                errors.append(e)

    def named(way):
        try:
            at = way()
            each(knock, dict.fromkeys(x[4][:2] for x in socket.getaddrinfo(*at, type=socket.SOCK_STREAM)))
        except (OSError, ValueError) as e:      # no such name
            if errors is not None:
                errors.append(e)

    def look():
        each(named, (lambda: (host, port), lambda: parts.door(host, port)))
        over.set()
    threading.Thread(target=look, daemon=True).start()
    over.wait(wait)
    return there.is_set()


class Question:
    """One question that is being answered."""

    def __init__(self, brain, where):
        self.brain, self.where, self.heard, self.look, self.missed = brain, where, time.monotonic(), 0.0, 0
        patience = getattr(brain, "patience", None)
        self.lease = Lease(patience) if patience else None          # without one the brain has a reason to finish by itself, see brain.py
        self.expired = False
        self.finished = threading.Event() if getattr(brain, "interactive", None) else None

    def silence(self):
        """Slow isn't offline. Let the next request interrupt a silent stream, not a healthy one."""
        warm, first = getattr(self.brain, "warming", False), True
        while not self.finished.wait(.12 if warm or not first else 1.05):
            quiet = time.monotonic() - self.heard
            if not warm and quiet < 1:
                continue
            if quiet >= 30 or self.brain.interactive(first, warm):
                if not self.finished.is_set():
                    self.expired = True
                    end(self)
                return
            first = False

    def unwanted(self):
        """Dropped a while ago, and still open: the program behind it says nothing any more, and every later question would wait for it."""
        if self.lease:
            if self.brain.asking and self.brain.dropped:            # asking first: before this question has its number, dropped still speaks of the one before it
                self.lease.drop()
            self.lease.kill(lambda: end(self))


OPEN, NEWS = [], threading.Condition()


def watch():
    while True:
        with NEWS:
            while not OPEN:
                NEWS.wait()
            now = list(OPEN)
        for q in now:
            q.unwanted()                        # before the look at the other end, which can take seconds
            t = time.monotonic()
            if t - q.heard < QUIET:
                q.missed = 0
            elif t >= q.look:
                q.missed = 0 if reaches(*q.where[1:], asking=True) else q.missed + 1
                q.look = time.monotonic() + (1 if q.missed else AGAIN)
                if q.missed > 1 and q in OPEN:          # twice, so that a hiccup costs nothing
                    end(q)
        time.sleep(.5)


def end(q):
    try:
        q.brain.kill()
    except Exception:
        pass


def slept():
    """The PC was asleep. The connections from before are dead, though nothing says so, and waiting for them takes minutes."""
    for q in list(OPEN):
        end(q)


def guard(brain, where):
    """The same brain. When nothing answers at `where` = (name, host, port) any more, its ask() ends with Away instead of waiting."""
    ask = brain.ask

    def asked(text, on_text=None, picture=None):
        q = Question(brain, where)

        def heard(piece):
            if q.expired:
                raise Down("The model stopped answering. Ask me again.")
            q.heard = time.monotonic()
            if on_text:
                on_text(piece)
        heard.rewind = getattr(on_text, "rewind", None)
        with NEWS:
            OPEN.append(q)
            NEWS.notify()
        try:
            if q.finished:
                threading.Thread(target=q.silence, daemon=True).start()
            result = ask(text, heard, picture)
            if q.expired:
                raise Down("The model stopped answering. Ask me again.")
            return result
        except Exception as e:
            e.asked = where[0]                  # so that he is told the right name
            if isinstance(e, NoReplay):
                raise
            if q.expired:
                raise Down("The model stopped answering. Ask me again.") from None
            if getattr(brain, "interactive", False) and not isinstance(e, Broke):
                raise                           # no second blocking connection probe on the user's thread
            if q.lease and q.lease.state == "killed":
                raise                           # ended here, so it says nothing about the other end
            if q.missed > 1 or isinstance(e, Broke) or not getattr(e, "who", None) and (not isinstance(e, Down) and parts.unsealed(e, where[0]) or BROKEN.search(str(e)) and not STAYS.search(str(e)) or not reaches(*where[1:], asking=True)):       # a refusal is an answer
                raise Away(where, e) from e
            raise
        finally:
            if q.finished:
                q.finished.set()
            q.lease and q.lease.over()          # before anybody can ask the next one
            OPEN.remove(q)
    brain.ask = asked
    return brain


threading.Thread(target=watch, daemon=True, name="line").start()
