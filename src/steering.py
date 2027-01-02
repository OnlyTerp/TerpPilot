"""Changing a job while it runs: "no, the other one", "skip that", "actually make it 5", "pause", "stop". Code reads the words and holds the hands, never a model.

    classify_steer_utterance(said, request)    what he wants changed, as a SteerEvent, or nothing. request: what the job was asked for
    SteeringQueue                              belongs to one job. The ears push into it, and whoever works asks it before every step

How a job uses it:
    q = SteeringQueue(request)
    q.checkpoint()                "go", "steered" or "stopped". Waits while he has paused
    q.poll()                      what he changed, for the planner, one change at a time (see SteeringQueue.poll)
    t = q.ticket(key, what)       before his yes is asked for, then q.approve(t) after it
    q.commit(key, do, t)          does what cannot be taken back, at most once for each key

What holds, in whatever order things happen:
- Every change takes back all approvals, also one that he is just being asked for: that yes was for what he wanted before.
- Nothing that cannot be taken back begins between his words and the planner's answer to them.
- What was done stays done. Its key is never used again, also when the new plan names it once more, and also when nobody knows whether it arrived.
- His words only ever hold, narrow or change the job. They are no yes to anything.
A doubtful sentence is no change: a job that turns because of the television is worse than one word said twice. Stopping has rules of its own (words.is_stop), and those lean the other way.
"""
import re
import threading
import time
from collections import deque
from dataclasses import dataclass, field

import mends
import reflex
import tongue
import words

KINDS = ("stop", "pause", "resume", "other", "skip", "amount", "replace", "dont")
LEAD = r"(?:(?:um|uh|oh|okay|ok|hey|no|nope|nah|wait|sorry|well|actually|please|just|and|but|then|can you|could you|now) )*"
TAIL = r"(?: (?:please|thanks|thank you|for now|now|actually|instead|then))*"
THIS = r"(?:that|this|it|them|those|these|(?:that|this|the (?:next|last|current|first|second|third)) (?:one|step|item|part|bit)|the (?:next|rest))"
NUMBER = r"(?P<n>\d+(?:\.\d+)?|[a-z]+(?: [a-z]+)?)"
whole = lambda *some: re.compile(rf"{LEAD}(?:{'|'.join(some)}){TAIL}")

# All of these have to be the whole sentence, in small letters and without marks: "she told me to pause the video" is none of them.
PAUSE = whole(r"(?:pause|wait|freeze)(?: (?:it|that|this|here|there|the job|everything|a (?:second|sec|moment|minute|bit)))?", r"(?:hold|hang) on(?: a)? (?:second|sec|moment|minute)", r"(?:one|just a) (?:second|sec|moment|minute)", r"take a break",
              r"mach (?:mal )?(?:eine )?pause", r"pause mal", r"warte(?: mal)?(?: kurz)?", r"(?:haz|hagamos) una pausa", r"pausa", r"espera(?: un (?:momento|segundo))?", r"(?:fais une|mets en) pause", r"attends(?: un (?:instant|moment|peu))?", r"faz uma pausa", r"fai una pausa", r"aspetta(?: un (?:attimo|momento))?")
RESUME = whole(r"(?:resume|unpause|continue|carry on|go on|keep going|go ahead|proceed)(?: (?:with (?:it|that|the job)|working|where you (?:left off|were)))?", r"(?:you can|let's) (?:continue|go on|carry on)", r"(?:mach |geht? )?weiter", r"weitermachen", r"continúa", r"sigue", r"reanuda",
               r"(?:reprends|continue|poursuis)", r"continua", r"continue", r"retoma", r"riprendi", r"vai avanti", r"prosegui")
SKIP = whole(rf"(?:skip|leave out|drop|forget(?: about)?|leave) (?P<it>{THIS})(?: out)?", r"überspring(?:e)? (?:das|den|die|es)", r"lass (?:das|den|die) (?:aus|weg)", r"(?:salta|sáltate|omite) (?:eso|esto|ese|esa|este|esta)", r"sáltatelo", r"saute (?:ça|celui-là|celle-là)", r"passe (?:ça|celui-là|celle-là)",
             r"(?:pula|salta) (?:isso|esse|essa|este|esta)", r"salta (?:questo|questa|quello|quella)")
SKIP_NAMED = re.compile(rf"{LEAD}(?:skip|leave out) (?:the |my )?(?P<x>[^ ]+(?: [^ ]+){{0,4}}?){TAIL}")
OTHER = whole(r"(?:i (?:meant?|want|said) )?(?:the|that) other(?: (?:one|guy|person|button|window|tab|file|page|chat|side))?", r"not (?:that|this) one(?: the other one)?", r"(?:that's |that was |it's )?(?:the )?wrong one(?: the other one)?")
WHICH = re.compile(rf"{LEAD}(?:i (?:meant?|want|said) )?(?P<x>(?:the|that) (?:[^ ]+ ){{1,3}}ones?){TAIL}")          # "no, the blue one". Only behind a no, see below
TURNS = re.compile(r"(?:(?:um|uh|oh|okay|ok|hey) )*(?:no|nope|nah|not|wait|sorry|actually|i meant?)\b")
AMOUNT = whole(rf"(?:make (?:it|that|them)|(?:change|set) (?:it|that) to|let's (?:do|make it)|i meant?) {NUMBER}(?: of (?:them|those|these))?")
SWAP = [re.compile(rf"{LEAD}(?:{x}){TAIL}") for x in (
    r"replace (?:it |that |this |them )?with (?P<new>.+?)", r"(?:replace|swap|exchange) (?P<old>.+?) (?:with|for|by) (?P<new>.+?)", r"(?:use|take|do|get|pick) (?P<new>.+?) instead of (?P<old>.+?)", r"(?P<new>[^ ]+(?: [^ ]+){0,3}) instead of (?P<old>.+?)",
    r"ersetz(?:e)? (?P<old>.+?) durch (?P<new>.+?)", r"(?:reemplaza|cambia|sustituye) (?P<old>.+?) por (?P<new>.+?)", r"remplace (?P<old>.+?) par (?P<new>.+?)", r"(?:substitui|substitua|troca|troque) (?P<old>.+?) por (?P<new>.+?)", r"sostituisci (?P<old>.+?) con (?P<new>.+?)")]
CHANGE = re.compile(rf"{LEAD}change (?P<old>.+?) (?:to|into) (?P<new>.+?){TAIL}")            # also how a new job begins, "change the wallpaper to blue", so what it names has to be in this one
INSTEAD = re.compile(rf"{LEAD}(?:use|take|do|get|pick) (?P<new>.+?) instead(?: (?:please|thanks))*")
SMALL = frozenset("the a an my your this that it them those these to of for with and or in on at".split())


@dataclass(frozen=True)
class SteerEvent:
    """One change. old and new are his own words; new is a number for an amount. What he did not say is empty, and the planner sees that."""
    kind: str
    said: str
    old: object = ""
    new: object = ""


def number(text):
    """An amount, in digits or in words."""
    if re.fullmatch(r"\d+(?:\.\d+)?", text or ""):
        return float(text) if "." in text else int(text)
    return None if text in ("max", "full", "maximum", "half", "halfway") else reflex.number(text or "")


def within(name, request):
    """Is this in what the job was asked for? "The mugs" is, in "add 3 coffee mugs"."""
    want, have = [w for w in words.clean(name) if w not in SMALL], set(words.clean(request))
    return bool(want) and all(w in have for w in want)


def classify_steer_utterance(said, request=""):
    """What this changes about the job that runs, or nothing. Nothing is what most sentences are."""
    text = " ".join(str(said or "").split())
    if not text or len(text) > 200:
        return None
    if words.is_stop(text):                     # knows quotes, questions and all languages, and stands alone: nothing below can turn a stop into less
        return SteerEvent("stop", text)
    if tongue.QUOTATION.search(text) or words.trails(text):
        return None                             # he reads something out, or he is not done talking
    line = " ".join(words.clean(text))
    for kind, rule in (("pause", PAUSE), ("resume", RESUME)):
        if rule.fullmatch(line):
            return SteerEvent(kind, text)
    if words.DONT.match(line):                  # "don't send it": the yes for that must be gone at once
        return SteerEvent("dont", text, new=line)
    if m := SKIP.fullmatch(line):
        return SteerEvent("skip", text, old=m["it"] or "")
    if (m := SKIP_NAMED.fullmatch(line)) and within(m["x"], request):
        return SteerEvent("skip", text, old=m["x"])
    if OTHER.fullmatch(line) or any(mends.of(c).only.fullmatch(text) for c in ("en", *(c for c in tongue.ALL if tongue.ALL[c].get("mends")))):
        return SteerEvent("other", text)
    if TURNS.match(line) and (m := WHICH.fullmatch(line)):
        return SteerEvent("other", text, new=m["x"])
    for rule in (*SWAP, CHANGE):
        if m := rule.fullmatch(line):
            old, new = m.groupdict().get("old") or "", m["new"]
            if old and not within(old, request) and (request or rule is CHANGE):
                return None                     # about something that this job has nothing to do with
            return SteerEvent("replace", text, old, new)
    got = next((x for m in mends.spoken() if request and (x := mends.fits(m, request, text)) and x[2] > 1), None)          # "not Alex, Sam", "make that Friday": of one kind with something in the request
    if (m := AMOUNT.fullmatch(line)) and (n := number(m["n"])) is not None:
        return SteerEvent("amount", text, number(got[0].casefold()) if got and number(got[0].casefold()) is not None else "", n)
    if m := INSTEAD.fullmatch(line):
        return SteerEvent("replace", text, got[0] if got and got[1][:1].isupper() else "", got[1] if got and got[1][:1].isupper() else m["new"])
    if got:
        old, new = (number(x.casefold()) for x in got[:2])
        return SteerEvent("replace", text, *got[:2]) if old is None or new is None else SteerEvent("amount", text, old, new)
    return None


@dataclass(eq=False)
class Ticket:
    """One question to him, and his yes to it. Good for one key, once, and only while he has changed nothing since it was asked."""
    key: str
    what: str
    turn: int
    yes: bool = field(default=False)


class SteeringQueue:
    """What he says about one running job. Any thread may push while another one works."""

    def __init__(self, request="", seen=()):
        """seen: keys of what is done already, for a job that goes on after a restart."""
        self.request = request
        self.moved = threading.Condition()      # guards all below
        self.turn = 0                           # goes up with every change. A ticket of an earlier one is worth nothing
        self.changes, self.open = deque(), []
        self.done, self.unsure = dict.fromkeys(seen), {}          # in the order they were done. unsure: begun, and nobody knows whether it arrived
        self.ended = self.held = False
        classify_steer_utterance("no, make that Sam", "tell Alex")          # his first "stop" must not wait until the rules are built
        words.is_stop("stop")

    # ---- the ears --------------------------------------------------------
    def push(self, said):
        """His words. What they change holds when this returns. Gives the change, or nothing if they were none."""
        event = classify_steer_utterance(said, self.request)
        if event:
            self.steer(event)
        return event

    def stop(self):
        self.steer(SteerEvent("stop", ""))

    def steer(self, event):
        with self.moved:
            if self.ended:
                return
            if event.kind == "resume":
                self.held = False
            else:
                gone = self.revoke()
                if event.kind == "stop":
                    self.ended = True
                    self.changes.clear()
                elif event.kind == "pause":
                    self.held = True
                else:
                    self.changes.append((event, gone))
            self.moved.notify_all()

    def revoke(self):
        """Under the lock: every approval is void, given or still being asked for. Which ones, for the planner."""
        self.turn += 1
        gone, self.open = [t.key for t in self.open], []
        return gone

    # ---- the hands -------------------------------------------------------
    def state(self):
        return "stopped" if self.ended else "paused" if self.held else "steered" if self.changes else "go"

    def checkpoint(self, wait=None):
        """Before every step. Waits while he has paused, for wait seconds at most: then it is "paused"."""
        end = None if wait is None else time.monotonic() + wait
        with self.moved:
            while self.state() == "paused" and (end is None or time.monotonic() < end):
                self.moved.wait(None if end is None else max(0, end - time.monotonic()))
            return self.state()

    def poll(self):
        """The oldest change that the planner has not heard of, or nothing:
        kind, said, old, new; revoked: whose approvals are gone; seen: what is done and must not be planned again; unsure: what may have arrived, so he has to be asked before it is tried anew."""
        with self.moved:
            if self.ended or not self.changes:
                return None
            event, gone = self.changes.popleft()
            return dict(kind=event.kind, said=event.said, old=event.old, new=event.new, turn=self.turn, revoked=gone, seen=list(self.done), unsure=list(self.unsure))

    @property
    def seen_keys(self):
        with self.moved:
            return frozenset(self.done) | frozenset(self.unsure)

    def ticket(self, key, what=""):
        """Before he is asked. Taken now, so that a change while the question stands makes his answer to it worthless. Nothing if there is nothing to ask at the moment."""
        with self.moved:
            if self.state() != "go" or key in self.done or key in self.unsure:
                return None
            self.open.append(t := Ticket(key, what, self.turn))
            return t

    def approve(self, ticket):
        """He said yes to it. Does that still count?"""
        with self.moved:
            if ticket not in self.open or ticket.turn != self.turn:
                return False
            ticket.yes = True
            return True

    def commit(self, key, do, ticket=None, *, free=False):
        """Does what cannot be taken back: "done", or why it was not done: "stopped", "paused", "steered" (poll first), "seen" (was done before) or "unapproved".
        free: this one needs no yes by the approval rules. Whether it does is theirs to say, not decided here."""
        with self.moved:
            if (state := self.state()) != "go":
                return state
            if key in self.done or key in self.unsure:
                return "seen"
            if not free and not (ticket in self.open and ticket.yes and ticket.key == key and ticket.turn == self.turn):
                return "unapproved"
            if ticket in self.open:
                self.open.remove(ticket)
            self.unsure[key] = None             # from here on it may arrive, whatever becomes of this program
        do()                                    # without the lock: his "stop" must not wait for a slow window. If this breaks, the key stays unsure
        with self.moved:
            del self.unsure[key]
            self.done[key] = None
        return "done"
