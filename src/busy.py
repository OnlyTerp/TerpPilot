"""A model server that is there and still cannot answer: busy, restarting, loading its model, or set up a little wrong. brain.py asks here whether to put a question once more.

It is put again only while nothing of its answer can have run, because steps run while they are written. The libraries do that by themselves too, but they sleep up to two
minutes when a service says so, and nobody could stop that or was told. So they are told not to (max_retries=0), and it is done here: at most SHORT seconds, "stop" ends it,
and a longer wait is told instead of waited for. Only a model that is being loaded is waited for longer, because that ends by itself.

awake() keeps a model in Ollama on this PC loaded while TerpPilot is being used. Ollama lets it go five minutes after its last question, and loading it again takes long.
"""
import email.utils
import math
import random
import re
import threading
import time
import urllib.error
from datetime import datetime, timezone

import small

SHORT, LOAD = 8, 180                # seconds: the longest wait for a busy server, and for one that loads its model
KEEP, AHEAD = 1800, 60              # seconds after the last answer in which a model is kept loaded, and how long before Ollama lets go it is asked not to
LOADING = re.compile(r"(?i)(?<!error )(?<!error while )(?<!error when )(?<!failed )(?<!failure )\bloading (?:the |a )?model|\bmodel is (?:still |currently )?(?:loading|being loaded)\b")
EMPTY = re.compile(r"(?i)\bno models? (?:is |are |was )?(?:currently )?loaded\b|\bno loaded models?\b")
UNLOADED = re.compile(r"(?i)\bmodel_not_loaded\b|\bmodel\b[^\r\n]{0,120}?\bnot (?:currently )?loaded\b")
MEMORY = re.compile(r"(?i)requires more (?:system |gpu )?memory|out of memory|insufficient (?:system |gpu )?(?:memory|resources)")
ROOM = re.compile(r"(?i)context_length_exceeded|exceed_context|context (?:length|size|window)|maximum context")
PLACE = re.compile(r"(?i)(?:page|file|endpoint|path|route) not found|unexpected endpoint|['\"]detail['\"]: ?['\"]not found|<html")
MONEY = re.compile(r"(?i)insufficient_quota|exceeded your current quota(?![\s\S]*\bretry in\b)|credit balance|insufficient (?:credits|balance|funds)")          # Gemini says the same of its limit for one minute, and then when to retry
tell = lambda text, aloud=False: None       # app.py puts it on the bar
spare = lambda: True                        # app.py says no while he plays: a game wants the graphics card for itself


def said(e):
    """Everything the server said about it."""
    return f"{e} {getattr(e, 'body', None) or ''}"


def status(e):
    """The number of an error. One that comes in the middle of a stream only has it inside."""
    n = getattr(e, "status_code", None) or getattr(e, "code", None)
    return int(n) if str(n).isdecimal() else 0


def cut(e):
    """Did the connection break, without a word from the server? Older versions of the libraries hand on what the program below them says, as it is."""
    return type(e).__name__ == "APIConnectionError" or type(e).__module__.startswith(("httpx", "httpcore")) and not late(e)


def late(e):
    return "Timeout" in type(e).__name__


def unmet(e):
    """Was nobody reached at all? Then nothing of the question went out, and it can wait for the line as long as he likes."""
    return any(type(x).__name__ in ("ConnectError", "ConnectTimeout") for x in (e, e.__cause__))


def cuts(e):
    """How often the question that ended with this may have arrived all the same."""
    seen = set()
    while e is not None and id(e) not in seen and not hasattr(e, "cuts"):
        seen.add(id(e))
        e = e.__cause__
    return e.cuts if e is not None and hasattr(e, "cuts") else 0


def full(e):
    """Was it more than the model has room for?"""
    return bool(ROOM.search(said(e))) and not MEMORY.search(said(e)) and status(e) in (0, 400, 413, 422, 500)


def hint(e):
    """After how many seconds the server wants to be asked again, or nothing if it does not say."""
    head = getattr(getattr(e, "response", None), "headers", None) or {}
    headers = {str(k).lower(): v for k, v in head.items()} if isinstance(head, dict) else head
    for name, part in (("retry-after-ms", 1000), ("retry-after", 1)):
        try:
            if math.isfinite(n := float(headers.get(name, "")) / part) and n >= 0:
                return n
        except (TypeError, ValueError):
            pass
    try:
        when = email.utils.parsedate_to_datetime(headers.get("retry-after") or "")
        return max(0.0, (when if when.tzinfo else when.replace(tzinfo=timezone.utc)).timestamp() - time.time())      # one without a zone means UTC, not the time here
    except (TypeError, ValueError, OverflowError):
        return None


def span(s):
    """40 seconds, about 5 minutes, about 3 hours."""
    if isinstance(s, bool) or not isinstance(s, (int, float)) or isinstance(s, float) and math.isnan(s):
        return "a moment"
    if isinstance(s, float) and not math.isfinite(s) or s > 172_800:
        return "more than two days"
    n, what = (max(1, math.ceil(s)), "second") if s < 90 else (math.ceil(s / 60), "minute") if s < 5400 else (math.ceil(s / 3600), "hour")
    return f"{'about ' * (what != 'second')}{n} {what}{'s' * (n != 1)}"


def setting(e, who, name=""):
    """What he has to put right in the server or in the setup, where whynot.py knows it only by its number. Nothing for all the rest."""
    text, who, n = said(e), who[:1].upper() + who[1:], status(e)
    if n in (401, 402, 403, 429):              # access and limits come first, even if the error mentions a model
        return ""
    if (EMPTY.search(text) or UNLOADED.search(text)) and not (MEMORY.search(text) or LOADING.search(text)):
        if not EMPTY.search(text):
            return f"{who} answers, but {name or 'the selected model'} is not loaded. Load it there, then ask me again."
        return f"{who} has no model loaded. Load {name or 'one'} there, then ask me again."
    if (n == 404 and PLACE.search(text)) or (n in (400, 405) and re.search(r"(?i)unexpected endpoint|unknown route", text)):
        return f"{who} answers, but no model is asked at that address. Check the address in the settings."
    return ""


def known(e):
    """Do the server's own words say what is wrong? Then asking in another form does not help."""
    text, n = said(e), status(e)
    return bool(n in (402, 429, 503, 529) or n == 0 and LOADING.search(text) or MONEY.search(text) or MEMORY.search(text) or full(e) or setting(e, ""))


class Tries:
    """One question, and how often it may be put again."""

    def __init__(self, brain, where):
        self.brain, self.where, self.once, self.since, self.waited = brain, where[:1].upper() + where[1:], False, None, 0.0
        self.disconnects, brain.cuts = getattr(brain, "cuts", 0), 0          # what the same order lost before it had to wait for the line, see mend() in app.py
        self.unmet = False

    def rest(self, seconds):
        """Waits, and says whether somebody still wants the answer."""
        start, off = time.monotonic(), lambda: self.brain.dead or self.brain.dropped
        while not off() and (left := start + seconds - time.monotonic()) > 0:
            time.sleep(min(.05, left))
        self.waited += time.monotonic() - start
        return not off()

    def again(self, e):
        """Nothing has come in yet. Is it worth asking once more? Then it has waited for that."""
        text, n, wait = said(e), status(e), hint(e)
        if self.brain.dead or self.brain.dropped or MONEY.search(text):
            return False
        if cut(e) or late(e) and not self.brain.slow:
            if unmet(e):
                if self.unmet:                  # whoever asked waits until somebody answers there again, see line.py
                    e.cuts = self.disconnects
                    return False
                self.unmet = True
            elif self.disconnects + self.once >= 2:
                return False
            else:
                self.disconnects += 1
            wait = random.uniform(.40, .55) * (self.disconnects or 1)
            tell(f"Lost the connection to {self.where}. Trying again in {wait:.1f} seconds. Say stop to cancel.")
            return self.rest(wait)
        if n in (0, 503) and LOADING.search(text):
            if self.since is None:
                self.since = time.monotonic()
                tell(f"{self.where} is still loading the model. I go on when it is ready.", True)
            return time.monotonic() - self.since < LOAD and self.rest(1)
        if self.once or self.disconnects or (n >= 500 and (MEMORY.search(text) or EMPTY.search(text) or UNLOADED.search(text) or full(e))):
            return False
        if n in (429, 503, 529):
            wait = 2 if wait is None else wait
            if wait > SHORT:
                return False
            if wait >= 1:
                tell(f"{self.where} is busy. I ask again in {span(wait)}.")
        elif n in (408, 409) or n >= 500:
            wait = .5
        else:
            return False
        self.once = True
        return self.rest(max(wait, .1))


# ---- a model that stays loaded ---------------------------------------------
USED, HELD, OTHER, DOOR = {}, set(), set(), threading.Lock()         # (server, model) -> when it last answered; those that somebody looks after already; servers that are no Ollama, asked once


def awake(address, model):
    """It has just answered. On this PC's Ollama it stays loaded for KEEP seconds from now, and what counts after that is Ollama's own time."""
    key = re.sub(r"/v1/?$", "", address), model
    with DOOR:
        if key[0] in OTHER:
            return
        new, USED[key] = key not in HELD, time.monotonic()       # one that was let go and is asked again still has its thread, asleep
        HELD.add(key)
    if new:
        threading.Thread(target=hold, args=key, daemon=True).start()


def let_go(address, model):
    """That conversation is over. Another one with the same model takes it up again with its next answer."""
    with DOOR:
        USED.pop((re.sub(r"/v1/?$", "", address), model), None)


def left(root, model):
    """In how many seconds Ollama will unload this model, by its own list. Nothing if it is not loaded, or if this is no Ollama."""
    try:
        got = small.get(root + "/api/ps")
        if "models" not in got:             # LM Studio says 200 to everything
            OTHER.add(root)
        for m in got["models"]:
            if model in (m.get("name"), m.get("model")) or f"{model}:latest" == m.get("name"):
                return (datetime.fromisoformat(m["expires_at"]) - datetime.now(timezone.utc)).total_seconds()
    except urllib.error.HTTPError:
        OTHER.add(root)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass


def hold(root, model):
    """An empty question starts Ollama's clock for this model anew and does nothing else: no word is read or written, the talk it has in memory stays, and how long the clock
    runs is what it was, also where he set that himself. It would load a model that is gone, so one that is gone, because he or another model wanted the room, is never asked."""
    key, pause = (root, model), AHEAD
    try:
        while True:
            time.sleep(pause)
            with DOOR:
                on = key in USED and time.monotonic() - USED[key] < KEEP
            rest = left(root, model) if on else None
            if rest is None or rest <= 1:
                return
            if rest <= AHEAD + 10 and spare():
                small.get(root + "/api/generate", dict(model=model, stream=False))
                pause = AHEAD / 2
            else:
                pause = max(AHEAD / 6, min(rest - AHEAD, 4 * AHEAD))
    except Exception:                       # only a comfort: without it the next answer waits for the model
        pass
    finally:
        with DOOR:
            USED.pop(key, None)
            HELD.discard(key)
