"""What he was asked, what he said to that, and what came of it. The page History shows it beside each request, and "what did I say yes to today?" is answered from here without a model.

Questions and answers have their own daily files. Call logs (including those from older versions) are read too. Both get the same scrubbed lines:
of a private window and of what others wrote to him there is only that something was asked. "Forget the last ten minutes" and "delete everything" take it with the logs.
An app or a site that he made private since is left out while it is read, as on the page "Last request".
"""
import functools
import json
import math
import re
import secrets
import time
from types import SimpleNamespace as Plain

import privacy
import sent
import words

MOST, LONG, SAID = 300, 6000, 3          # questions on the page; characters of one there; how many are said out loud
LINK = re.compile(r"https?://[^\s/\"]+")
UNSURE = {"unproven", "unverified"}
OVER = {"gone", "too late", "later", ""}          # it went away, or stepped back for something else, before he had answered
SPAN = r"(?: (?P<span>today|yesterday|this week|so far|so far today|earlier|earlier today))?"
ASK = re.compile(r"(?:tell me |show me |list )?what (?:all |else )?(?:(?:did|have) )?i (?:just )?(?:"
                 r"(?:say|said|answer|answered|click|clicked) (?P<way>yes (?:or|and) no|yes|no) to"
                 r"|(?P<yes>approve|approved|allow|allowed)(?= )|(?P<no>refuse|refused|decline|declined|turn down|turned down)(?= ))" + SPAN)


class Journal:
    """Under Session.PEN. One file per day and per start of the program, independent of the space left for talk.
    Two programs at once, or one that crashed after a yes, never share a file: an answer or an outcome would go to the wrong question.
    The question, answer and outcome stay together across midnight and dropped calls. No text waits in memory.
    """
    path, day, torn, opened, waiting, result = None, "", False, False, False, False

    def __init__(self, logs):
        self.logs = logs

    def write(self, kind, row, line):
        if kind == "hold":
            self.logs.mkdir(parents=True, exist_ok=True)        # he may have deleted the folder since
            if not privacy.log_folder(self.logs):
                raise OSError("Not a local call log folder")
            day = time.strftime("%Y-%m-%d")
            if not self.path or not self.result and day != self.day or not privacy.journal(self.path):
                while True:
                    path = self.logs / f"{day}_{secrets.token_hex(4)}.answers"
                    try:
                        with path.open("x", encoding="utf-8") as out:
                            out.write(privacy.journal_head(path))
                    except FileExistsError:
                        continue
                    self.day, self.path = day, path
                    break
            self.opened = True
            self.asked = row.get("asked")
            self.own = row.get("job", not row.get("who"))
            self.result |= bool(self.own)
        elif kind == "answer" and self.opened and row.get("asked") == self.asked:
            self.opened = False
            self.waiting |= bool(self.own and row.get("yes"))
        elif kind == "step" and self.waiting:
            self.waiting = False
        elif kind == "result" and self.result:
            # Keep the outcome, not the planner's explanation or other details of the call.
            outcome = {k: row[k] for k in ("at", "kind", "ms", "status", "say") if k in row}
            line = json.dumps(outcome, ensure_ascii=False, default=str) + "\n"
            self.result = self.waiting = False
            if self.own:
                self.opened = False
        else:
            return
        if self.torn:                           # a full disk can take half a line, and the next one must not hang on to it
            line = "\n" + line
        self.torn = True
        if not privacy.log_folder(self.logs) or not privacy.journal_file(self.path):
            raise OSError("Confirmation history changed")
        with self.path.open("r+", encoding="utf-8", errors="replace") as out:
            if out.readline(96) != privacy.journal_head(self.path):
                raise OSError("Confirmation history changed")
            out.seek(0, 2)
            out.write(line)
        self.torn = False


# ---- reading the logs ----
def entries(path):
    """Both views of History must ignore the same damaged lines, even when the JSON parses."""
    with path.open("r", encoding="utf-8", errors="replace", buffering=8192) as lines:
        yield from records(lines)


def records(lines):
    def number(x):
        return type(x) in (int, float) and math.isfinite(x)

    # Split at actual log boundaries only. U+2028 and U+0085 can be part of a request.
    for line in lines:
        try:
            e = json.loads(line)
            if not isinstance(e, dict) or not number(e.get("at")):
                continue
            kind = e.get("kind")
            if kind == "hold":
                valid = isinstance(e.get("what"), str)
            elif kind == "answer":
                valid = isinstance(e.get("yes"), bool)
            elif kind == "step":
                valid = isinstance(e.get("text"), str) and isinstance(e.get("ok"), bool)
            elif kind == "result":
                valid = number(e.get("ms")) and isinstance(e.get("status"), str) and isinstance(e.get("say"), str)
            elif kind == "trace":
                valid = (isinstance(e.get("goal"), str) and isinstance(e.get("way"), str)
                         and isinstance(e.get("whole", ""), str) and (e.get("acted") is None or number(e["acted"])))
            elif kind == "page":
                valid = isinstance(e.get("url"), str) and isinstance(e.get("title"), str)
            else:
                continue
            if valid:
                yield e
        except (ValueError, RecursionError, OverflowError):
            continue


class Ledger:
    """The questions of one log, in the order they were asked. It is given one line after the other."""

    def __init__(self):
        self.all, self.open, self.waits = [], None, []         # open: the question that has no answer yet; waits: a yes of this request that nothing has come of yet
        self.mine = []                                          # what was asked in the request that is running

    def line(self, e):
        """Gives the question when this line is the answer to it."""
        kind = e["kind"]
        if kind == "hold":
            who = "" if e.get("who") in (sent.SHUT, privacy.GONE) else str(e.get("who") or "")
            own = bool(e.get("job", not who))         # asked for the request that he gave it. What another program does after a yes, no log of ours says
            self.open = dict(at=e["at"] if isinstance(e.get("at"), (int, float)) else 0.0, what=str(e.get("what") or ""), item=str(e.get("item") or ""), who=who, n=e.get("asked"), yes=None, how="", own=own, came="", ok=None)
            if isinstance(e.get("receipt"), str):
                self.open["receipt"] = e["receipt"]
            self.all.append(self.open)
            if own:
                self.mine.append(self.open)
        elif kind == "answer" and self.open and e.get("asked") in (None, self.open["n"]) and e.get("receipt") in (None, self.open.get("receipt")):         # an answer to a question of another log, or a forgotten one, is not taken for this one
            x, self.open = self.open, None
            x["yes"], x["how"] = bool(e.get("yes")), str(e.get("how") or "")
            if x["yes"] and x["own"]:
                self.waits.append(x)
            return x
        elif kind == "step":
            for x in self.waits:
                x["came"], x["ok"] = str(e.get("text") or ""), bool(e.get("ok"))
            self.waits = []
        elif kind == "result":
            self.apart(e)
            for x in self.waits:                                # no step came after it
                x["came"], x["ok"] = "" if e.get("status") == "stopped" else str(e.get("say") or ""), False if e.get("status") in ("fail", "error", "declined") else None
            for x in self.mine:
                x["end"] = str(e.get("status") or "")
            self.waits, self.mine = [], []
            if self.open and self.open["own"]:                  # nobody answered it, and the request is over
                self.open = None


    def apart(self, e):
        """A request that broke off, as in a crash, has no result. What the next one in the same log did did not come of its yes."""
        try:
            start = e["at"] - e["ms"] / 1000 - 5          # the clocks are not the same one
        except (KeyError, TypeError):
            return
        for x in [x for x in self.mine if x["at"] < start]:
            x.update(came="", ok=None, lost=True)
            self.mine.remove(x)
        self.waits = [x for x in self.waits if not x.get("lost")]
        if self.open and self.open.get("lost"):
            self.open = None


def read(logs, since=0.0, most=MOST):
    """Every question since then, the newest first."""
    out, seen = [], {}
    for path in (*sorted(privacy.journals(logs), reverse=True), *sorted(logs.glob("*.jsonl"), reverse=True)):
        try:
            if path.stat().st_mtime < since:
                continue
            book = Ledger()
            for e in entries(path):
                book.line(e)
        except OSError:                         # it went away just now: he had it forgotten
            continue
        for x in book.all:
            if x["at"] < since:
                continue
            if tag := x.get("receipt"):
                if old := seen.get(tag):
                    # The copy in the log of a day stands between lines of other starts and programs. His answer there has
                    # the mark of its question, so it counts when the first copy was cut short. What came next has none.
                    if old["yes"] is None and x["yes"] is not None:
                        old.update(yes=x["yes"], how=x["how"])
                    continue
                seen[tag] = x
            out.append(x)
    return sorted(out[::-1], key=lambda x: x["at"], reverse=True)[:most]


# ---- what may be seen of it ----
def cover():
    hide = sent.Cover(Plain(goal=""), (), sent.BOOK.veiled)

    @functools.lru_cache(None)              # the same question is looked at more than once, and can be a long list
    def covered(text):
        if privacy.names.all() and any(privacy.names.hides(url=url) for url in set(LINK.findall(text))):        # "enzianbank.com" is Enzian Bank
            return sent.HIDDEN
        return hide(text)
    return covered


def question(x, hide):
    """The question as it stood on the card. One name in it that is private by now is enough to leave out all of it."""
    lost = {sent.SHUT: "Something in a private window. What it was is not kept.", privacy.GONE: "What it asked is not kept."}
    if x["what"] in lost:
        return lost[x["what"]]
    text = f"{x['what']}: {x['item']}" if x["item"] else x["what"]
    text = hide(text)                       # all of it at once: a name can begin in one line and end in the next
    if text == sent.HIDDEN or hide(x["who"]) == sent.HIDDEN:
        return "Something in an app or on a site that is private. It is left out here."
    return text if len(text) <= LONG else f"{text[:LONG]} ... and {len(text) - LONG} more characters"


def answer(x):
    if x["yes"] is None:
        return "No answer of yours is in the log"
    if x["how"] == "stop":
        return "You stopped it, so that was a no"
    if x["how"] in OVER:
        return "It was over before you answered" if not x["yes"] else "You said yes"
    return f"You {'said' if x['how'] == 'voice' else 'clicked' if x['how'] == 'click' else 'answered'} {'yes' if x['yes'] else 'no'}"


def came(x, hide):
    """What came of it, only as far as the log says so."""
    if not x["yes"]:
        return ""
    if not x["own"]:
        return "What it did then is not in this log."
    end, shut = x.get("end"), question(x, hide).startswith("Something in ")
    text = "" if shut else hide(x["came"])
    if text in (sent.HIDDEN, sent.SHUT, privacy.GONE):
        text = ""
    if x["ok"] is False:
        return f"That did not work{': ' + text if text else '.'}"
    if x["ok"] is None and (end == "stopped" or not text):
        return "You stopped it after that." if end == "stopped" else "What came of it is not in the log."
    text = dot(text or "The step went through")
    return text + (" But I could not make sure that it worked." if end in UNSURE else " You stopped the rest." if end == "stopped" else "")


def shown(x, hide):
    """One of them, ready for the page."""
    return dict(at=x["at"], ask=question(x, hide), who="" if hide(x["who"]) == sent.HIDDEN else x["who"], yes=x["yes"], by=answer(x), came=came(x, hide), ok=x["ok"] is not False)


def step(x, hide):
    """The same as a line among the steps of its request, where what came of it stands right below."""
    return dict(text=answer(x), ask=question(x, hide), at=x["at"], ok=True)


def page(logs, days=privacy.ANSWER_DAYS):
    hide = cover()
    return [shown(x, hide) for x in read(logs, time.time() - days * 86400)]


# ---- when he asks ----
def quick(said):
    """The step for "what did I say yes to today?", or nothing. said: his words, without what stands around them."""
    if not (m := ASK.fullmatch(said)):
        return None
    way = "yes" if m["yes"] else "no" if m["no"] else m["way"]
    return dict(answers=way if way in ("yes", "no") else "both", span=m["span"] if m["span"] in ("yesterday", "this week") else "today")


def told(logs, answers="yes", span="today"):
    """What he hears: how many, and the last three."""
    now = time.localtime()
    day = lambda back: time.mktime((now[0], now[1], now[2] - back, 0, 0, 0, 0, 0, -1))
    start, end = dict(yesterday=(day(1), day(0))).get(span) or (day(6) if span == "this week" else day(0), float("inf"))
    kinds = dict(yes=(True,), no=(False,)).get(answers, (True, False))
    rows = [x for x in read(logs, start, None) if x["at"] < end and x["yes"] in kinds and (x["yes"] or x["how"] not in OVER)]
    when = "In the last seven days" if span == "this week" else span.capitalize()
    what = dict(yes="yes", no="no").get(answers, "yes or no")
    if not rows:
        return f"{when}, no {what if answers != 'both' else 'yes and no no'} of yours is in my log."
    hide, out = cover(), [f"{when} you said {what} to {len(rows)} thing{'s' * (len(rows) != 1)}." + (f" The last {SAID}:" if len(rows) > SAID else "")]
    for x in rows[:SAID]:
        at = time.strftime("%H:%M" if span != "this week" else "%A %H:%M", time.localtime(x["at"]))
        first = f"{at}, {'yes' if x['yes'] else 'no'}: " if answers == "both" else f"{at}: "
        out.append(first + (f"{x['who']} asked: " if x["who"] and hide(x["who"]) != sent.HIDDEN else "") + dot(brief(question(x, hide), 140)))
        if (then := came(x, hide)) and x["own"]:
            out.append(dot(brief(then, 110)))
    return " ".join(out) + (" The panel has all of them, under History." if len(rows) > SAID else "")


def brief(text, most):
    text = " ".join(words.shown(re.sub(r"https?://\S+", "a link", text)).split())
    return text if len(text) <= most else text[:most].rsplit(" ", 1)[0].rstrip(".,;: ") + " and so on"


def dot(text):
    return text if text[-1:] in tuple(".!?\u2026") else text + "."
