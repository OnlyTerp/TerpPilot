"""Is the other end still there? Notices that the internet or the model at home went away while a question is open, so the request can wait for it.

Claude Code by itself keeps trying in silence for three minutes and then gives up (measured 2026-12-23). Here it is known after a few seconds,
and the question is asked again as soon as something answers. Nothing is looked up as long as no question is open.
"""
import re
import socket
import threading
import time

import parts

QUIET, AGAIN = 2.5, 5             # seconds without a word before somebody looks, and between two looks
BROKEN = re.compile(r"(?i)unable to connect|connection (error|refused|reset|closed|aborted)|ECONN|ETIMEDOUT|ENOTFOUND|EAI_AGAIN|getaddrinfo|socket hang up|fetch failed|error sending request")
HOME = ("127.0.0.1", "localhost", "::1")


class Down(RuntimeError):
    """The model cannot be used right now. The text is for him."""


def mistrust(e, name):
    """Something answers, but not as `name` would: what to do about that, or "". The words are those of Claude Code and of Python."""
    said, seen = "", set()
    while e is not None and id(e) not in seen:
        seen.add(id(e))
        said, e = f"{said} {e}", e.__cause__ or e.__context__
    if re.search(r"(?i)certificate (?:is not yet valid|has expired)|CERT_(?:NOT_YET_VALID|HAS_EXPIRED)", said):
        return f"The secure connection to {name} fails. The date or time of this PC may be wrong: look in Windows Settings, Time and language."
    if re.search(r"(?i)self[- ]signed certificate|CERTIFICATE_VERIFY_FAILED|certificate verif|SELF_SIGNED_CERT|UNABLE_TO_(?:GET_ISSUER|VERIFY)|unable to (?:get local issuer|verify the first) certificate|does not match certificate's altnames|hostname mismatch|sign in to network or proxy", said):
        return f"Something else answers in place of {name}. If this Wi-Fi has a sign-in page, sign in there first. If not, Windows does not trust a filter or virus scanner on the way."
    return ""


class Away(Down):
    """Nothing answers there, or something that is not it. That passes, so whoever asked may wait for back()."""

    def __init__(self, where, e=None):
        name, self.host, self.port = where
        super().__init__(mistrust(e, name) or (f"Nothing answers at {name}." if self.host in HOME else f"{name} cannot be reached."))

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


def reaches(host, port, wait=4, asking=False):
    """Looking up a name in vain can take far longer than `wait`, and nothing ends that early, so it happens beside."""
    found, refused = [], []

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


class Question:
    """One question that is being answered."""

    def __init__(self, brain, where):
        self.brain, self.where, self.heard, self.look, self.missed = brain, where, time.monotonic(), 0.0, 0


OPEN, NEWS = [], threading.Condition()


def watch():
    while True:
        with NEWS:
            while not OPEN:
                NEWS.wait()
            now = list(OPEN)
        for q in now:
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
            q.heard = time.monotonic()
            if on_text:
                on_text(piece)
        with NEWS:
            OPEN.append(q)
            NEWS.notify()
        try:
            return ask(text, heard, picture)
        except Exception as e:
            if q.missed > 1 or not getattr(e, "who", None) and (not isinstance(e, Down) and mistrust(e, where[0]) or BROKEN.search(str(e)) or not reaches(*where[1:], asking=True)):       # a refusal is an answer
                raise Away(where, e) from e
            raise
        finally:
            OPEN.remove(q)
    brain.ask = asked
    return brain


threading.Thread(target=watch, daemon=True, name="line").start()
