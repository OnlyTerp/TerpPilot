"""Local evidence for one explicitly requested chess game. No input, storage or model calls."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .core import Rect, Screen, flat

PLAY = re.compile(r"^(?:(?:please|can you|would you|could you|i want you to) )*(?:play(?: out)?|finish|win|continue(?: playing)?|keep playing) "
                  r"(?:(?:a|the|this|my|our|current|full|whole|entire|new|game|match|of|on) )*(?:chess|lichess)\b")
MOVE = r"(?:move|turn) (?:number )?#?[\w-]+|(?:the |your |my )?(?:[\w-]+ ){1,3}moves?"
KEEP = re.compile(r"\b(?:don't|do not|never) stop (?:after|on|at) (?:" + MOVE + r")\b|\buntil i (?:say |tell you to )?stop\b")
PLAN = re.compile(r"\b(?:think|look|plan|compare|consider|evaluate)(?: (?!(?:play|make|do|stop|only|until|then|after|and|but)\b)[\w-]+){0,6}? moves?\b(?: (?:each|every) turn)?")
ADVICE = re.compile(r"\b(?:castle|develop|promote|capture|move|trade|sacrifice|exchange) (?:[\w-]+ ){0,3}only on (?:" + MOVE + r")\b"
                    r"|\b(?:and |but |then |, )on (?:" + MOVE + r"),? (?=(?:castle|develop|promote|capture|move|trade|sacrifice|exchange|check)\b)")
AFTER = re.compile(r"\b(?:chess|game|match|lichess)(?: for me)?[,.]? (?:and |then |and then )(?:please )?(?:stop|pause|hand control back)[.!]?$"
                   r"|\bstop (?:when|once|after|at) (?:(?:the )?(?:match|game)(?: ends| is over|'s over)?|it(?: ends| is over|'s over)|checkmate|stalemate|we win or lose)(?=[.!]|$|,? (?:and|but)\b)")
LIMIT = re.compile(r"\b(?:stop|pause|quit|halt|end|until|through|up to|moves?|turns?|seconds?|minutes?|hours?|puzzles?|lessons?|"
                   r"explain|teach|hand (?:control|it) back|take over|play the rest|opening only|"
                   r"(?:finish|play|do|only|just|(?:chess|lichess|game|match|play|for me|as white|as black|only|just) for) (?:just |only )?(?:the |this |my )?(?:first (?:half|part|phase)|opening)(?= of\b| only\b|[.,!?]|$))\b")


def requested(goal: str) -> bool:
    line = flat(goal).casefold().replace("’", "'")
    if not PLAY.search(line):
        return False
    line = AFTER.sub(" ", KEEP.sub(" ", line))
    # An instruction to execute the moves or stop there overrides tactical advice.
    if not re.search(r"\b(?:and|then) (?:play|make|do) (?:it|that|those|them)\b", line):
        line = ADVICE.sub(" ", PLAN.sub(" ", line))
    return not LIMIT.search(line)


OURS = re.compile(r"(?:(?:it(?:'s| is) )?your (?:turn|move)|you (?:are )?to move)")
THEIRS = re.compile(r"(?:opponent(?:'s)? (?:turn|move)|(?:your )?opponent is thinking|waiting for (?:your |the )?opponent(?:'s move)?)")
RESULT = re.compile(r"(?:(?:white|black|you|your opponent|opponent) (?:has |have )?(?:won|wins?|lost|loses|resigned|resigns|timed out)"
                    r"(?: by (?:checkmate|resignation|timeout|time|abandonment|forfeit))?|checkmate|stalemate|game drawn|"
                    r"draw by (?:agreement|repetition|stalemate|insufficient material)|1-0|0-1|½-½|1/2-1/2)")
NUMBER = re.compile(r"move ([1-9]\d{0,3})(?:[.:] (.+))?")
SAN = r"(?:[KQRBN]?[a-h]?[1-8]?x?[a-h][1-8](?:=[QRBN])?|O-O(?:-O)?)[+#]?"
HISTORY = re.compile(r"([1-9]\d{0,3})\.(\.\.)? *" + SAN + r"(?: +(" + SAN + r"))?")


@dataclass(frozen=True)
class Spot:
    row: int | None
    at: Rect | None

    def near(self, other: Spot) -> bool:
        a, b = self.at, other.at
        if a and b:
            return abs(a.x + a.w / 2 - b.x - b.w / 2) <= 150 and abs(a.y + a.h / 2 - b.y - b.h / 2) <= 75
        return self.row is not None and self.row == other.row


class Board:
    """Only full status lines and numbered chess notation. Ignore buttons, clocks and free-form predictions."""
    def __init__(self, screen: Screen, picture: Any):
        self.ours, self.theirs, self.results, self.counters, self.history = [], [], [], [], []
        def spot(row, rect):
            # Anchor to the window, which may have moved between two readings.
            if rect and screen.frame:
                rect = Rect(rect.x - screen.frame.x, rect.y - screen.frame.y, rect.w, rect.h)
            return Spot(row, rect)
        for r in screen.rows:
            if r.kind == "text" and not r.secret:
                self.line(r.label or r.value, spot(r.id, r.frame))
        if picture:
            for item in picture.lines:
                self.line(item[0], spot(None, item[1]))

    def line(self, text: str, spot: Spot) -> None:
        text = flat(text).replace("’", "'").replace("–", "-").replace("−", "-").rstrip(".!…")
        if m := HISTORY.fullmatch(text):
            self.history.append((int(m[1]) * 2 - int(not m[2] and not m[3]), spot))
            return
        t = text.casefold()
        if m := NUMBER.fullmatch(t):
            self.counters.append((int(m[1]), spot))
            t = m[2] or ""
        if OURS.fullmatch(t):
            self.ours.append(spot)
        elif THEIRS.fullmatch(t):
            self.theirs.append(spot)
        elif RESULT.fullmatch(t):
            self.results.append((t, spot))


class Match:
    """The planner can ask for another reading. It cannot grant itself a result or another game."""
    def __init__(self):
        self.target = None
        self.tab = None
        self.anchors: list[Spot] = []
        self.initial: set[str] = set()
        self.moved = self.pending = self.opponent = False
        self.tries = self.number = self.ply = 0
        self.candidate = None
        self.doubt = 0

    def pin(self, s: Screen) -> None:
        if self.target is None:
            self.target = s.key, s.url
            self.tab = self.selected(s)

    @staticmethod
    def selected(s: Screen) -> int | None:
        return next((r.id for r in s.rows if r.kind == "tab" and r.selected), None) if s.is_browser else None

    def local(self, spot: Spot) -> bool:
        return not self.anchors or any(spot.near(at) for at in self.anchors)

    def blocked(self, board: Board) -> bool:
        """The browser can update its turn or result while the planner is working."""
        return any(self.local(at) for at in board.theirs) or any(
            self.local(at) and line not in self.initial for line, at in board.results)

    def read(self, board: Board) -> tuple[str, str]:
        """Return play, wait, done or unproven. Only new board evidence can renew the allowance."""
        local = self.local
        ours = [s for s in board.ours if local(s)]
        theirs = [s for s in board.theirs if local(s)]
        if not self.anchors:
            self.anchors = ours + theirs or [s for _, s in board.counters] or [s for _, s in board.history]
        results = [(line, at) for line, at in board.results if local(at)]
        if results and (not self.anchors or not self.moved and not (ours or theirs)):
            return "unproven", "I couldn't verify a live game in this window."
        if not self.moved:
            self.initial.update(line for line, _ in results)
        fresh = [(line, at) for line, at in results if line not in self.initial]
        if self.moved and (fresh or self.candidate):
            if not fresh or len({line for line, _ in results}) != 1:
                return "unproven", "I couldn't confirm a single result on this board."
            line, spot = fresh[0]
            if self.candidate and (self.candidate[0] != line or not self.candidate[1].near(spot)):
                return "unproven", "The result changed before I could confirm it."
            if self.candidate and not (ours or theirs):
                return "done", "The board shows " + line.capitalize() + "."
            self.candidate = line, spot
            self.doubt += 1
            if self.doubt > 2:
                return "unproven", "The board still shows an active turn."
            return "wait", ""
        if theirs:
            self.opponent = True
            return "wait", ""
        if self.opponent and not ours:
            return "wait", ""
        number = max((n for n, at in board.counters if local(at)), default=0)
        ply = max((n for n, at in board.history if local(at)), default=0)
        advanced = self.opponent or self.number < number or self.ply < ply
        self.opponent = False
        self.number, self.ply = max(number, self.number), max(ply, self.ply)  # no credit for replaying an earlier position
        if self.pending and advanced:
            self.tries, self.pending = 0, False
        if self.tries >= 8:
            return "unproven", "I couldn't confirm another move or a result on this board."
        return "play", ""
