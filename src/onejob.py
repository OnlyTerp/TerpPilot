"""Two orders in one sentence: "Run the game and mute the sound." A part that only knows the first half must not take all of it and call it done.

Only the parts that came with 0.5.4 are held to it. What they do not know goes to the brain, which gets the whole sentence, as before there was such a part.
"""
import re

import reflex
import tongue
import words

VERBS = set("""add adjust align append apply arrange attach bold build bump bring calculate call cancel change check clean clear close colour color combine commit compile compress connect convert copy correct count
create crop cut delete do draw download drop duplicate edit empty enable enter exchange export extract fill filter find finish fix format get give group hide highlight import insert install join keep label leave link list
lower mail make mark merge move mute name normalize open paste place print pull push put raise read refactor remove rename replace reply resize restore rotate run save scale search select send set show sort split start
stop sum swap switch sync tag take tell test tidy total translate trim turn undo unzip update upload use write zip""".split())
ASKS = re.compile(r"(?i)^\W*(?:what|who|when|where|why|how|which|is|are|was|were|does|did|has|have)\b")

# Look at the unabridged request, not the cleaned-up name that a shortcut
# would see. A qualification can apply to the first step as well as the last.
QUALIFIES = re.compile(r"(?i)\b(?:but not|except for|unless|because|only if|(?<!tell me )if (?:it|this|that|there|they|you find|the)\b|"
                       r"(?:no|wait|actually),\s*(?:the |that |a |an |use |make |i meant )|"
                       r"at (?:[0-9]{1,2}(?::[0-9]{2})?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|noon|midnight))\b")
JOINT = re.compile(r"(?i)(?:[.!?;,]\s+|\s+(?:and(?: then)?|then)\s+)(?:then |and )?")
LINK = re.compile(r"(?i)\b(?:then|and)\b|[,;.!?]\s")
ORDER = re.compile(r"(?i)(?:" + "|".join(sorted(VERBS)) + r"|unmute|pause|play|scroll|summarize|press|next|previous|go)\b")


def qualified(goal):
    if not QUALIFIES.search(goal):
        return False
    text = reflex.LITERAL.sub(" ", goal)
    if not QUALIFIES.search(text):
        return False
    # A time on a reminder belongs there. A condition on an order does not.
    return not (re.search(r"(?i)\b(?:remind(?:er)?|alarm|wake|timer|schedule|every)\b", text)
                and not LINK.search(text) and not re.search(r"(?i)\b(?:if|unless|because|but|except)\b", text))


def shortcuts(goal, pieces):
    """Never let one loose match eat a second request. Keep the ordinary
    splitter's rules for names, quotations, searches and reversed order.
    A comma can also separate two clear commands; don't invent one where
    the words may be part of a message, a title or a correction."""
    if tongue.code != "en":
        # A translated first command does not license ignoring the rest.
        # Keep the language's own grammar for conjunctions inside a command.
        clauses = tongue.turned(tongue.code, goal)
        if clauses and all(known for _, known in clauses):
            return pieces
        if len(clauses) > 1 or tongue.known(tongue.code).join.search(tongue.plain(goal)) or LINK.search(goal):
            return None
    if len(pieces) > 1 or not LINK.search(goal):
        return pieces
    text = reflex.LITERAL.sub(" ", goal)
    if not LINK.search(text) or reflex.WHOLE.match(goal) or reflex.summed(goal) or reflex.ambiguous(goal):
        return pieces
    for m in JOINT.finditer(text):
        left, right = text[:m.start()].strip(), text[m.end():].strip()
        if not left or not right:
            continue
        if not (ORDER.match(right) or ASKS.match(right)):
            if left.casefold() == right.casefold():
                return None                     # repetition or two orders? Don't consume just one
            continue
        if reflex.PAIR.search(text) or reflex.TITLES.search(text) or reflex.ONE_BUTTON.match(text, m.start()):
            continue
        if not (ORDER.match(left) or ASKS.match(left) or words.has_order(left) or reflex.shaped(left)):
            continue
        # Don't manufacture two independent actions out of a qualification
        # ("close all the tabs and keep the schedule open"), a follow-up
        # question or an edit whose target can change under the first step.
        if (text != goal or reflex.HUNT.match(reflex.plain(left)) or reflex.TAKEN.search(text)
                or ASKS.match(right) or re.match(r"(?i)(?:keep|leave|edit|fill|mark|remove|fix|save|delete|send|write|reply|publish|commit|push)\b", right)
                or reflex.FIRST.search(right) or reflex.ALL_LATER.search(right) or LINK.search(right)
                or reflex.LENS.search(text) and any(re.fullmatch(r"(?i)(?:un)?mute", s) for s in (left, right))
                or re.match(r"(?i)(?:tell|ask|type|write|send|message|email|reply|dictate|say|remember|note)\b", left)):
            return None
        return [left, right]
    return pieces


NEW = {"before", "callnotes", "call", "chat", "engine", "jobs", "listed", "loop", "roblox"}


def _linked(goal):
    return bool(LINK.search(goal) or tongue.code != "en" and tongue.known(tongue.code).join.search(tongue.plain(goal)))


def outstanding(goal, steps):
    """A receipt for a native step does not cover a later order. Take only
    his words, never a command quoted in a message or a title."""
    if not _linked(goal):
        return ""
    pieces = tongue.parts(goal)
    if len(pieces) == 1 and not (reflex.LITERAL.search(goal) or reflex.WHOLE.match(goal) or reflex.ambiguous(goal) or reflex.TAKEN.search(goal)):
        # A comma can keep the shortcuts together even between two orders.
        pieces = JOINT.split(goal)
    n = sum(s["do"] not in ("window", "peek", "wait") for s in steps)
    for piece in pieces[n:]:
        piece = piece.strip()
        if (ORDER.match(piece) or words.has_order(piece)) and not any(
                piece.casefold() in str(s.get(k) or "").casefold() for s in steps for k in ("text", "subject", "title", "words")):
            return piece
    return ""


def besides(goal):
    """How many orders he gave besides the one in his words that went wrong."""
    if not _linked(goal):
        return 0
    pieces = tongue.parts(goal)
    if len(pieces) == 1 and not (reflex.LITERAL.search(goal) or reflex.WHOLE.match(goal)):
        pieces = JOINT.split(goal)
    orders = [p for p in pieces if (ORDER.match(p.strip()) or words.has_order(p)) and not re.fullmatch(r"(?i)\W*save(?: (?:it|this|that|(?:the |this )?file))?\W*", p)]
    return max(0, len(orders) - 1)


def repeats(step, steps):
    """A second plan cannot send the same draft by writing it afresh."""
    def act(s):
        a = str(s.get("act") or "").strip().casefold()
        if s["do"] == "chat" and a == "reply" or s["do"] == "mail" and s.get("send"):
            return "send"
        return a
    return step.get("do") in ("mail", "event", "chat") and any(
        s["do"] == step["do"] and act(s) == act(step) for s in steps)


class Whole(dict):
    """A new shortcut sharing a step name with an older one. Only for an entire order."""


LOOSE = re.compile("|".join(x.pattern.removeprefix("(?i)") for x in (QUALIFIES, LINK)), re.I)


def loose(goal):
    """Can there be more than one thing in it? Asked for every request, so only the words between two orders are looked for."""
    return bool(LOOSE.search(goal) or tongue.code != "en" and tongue.known(tongue.code).join.search(tongue.plain(goal)))


def left_out(step, goal, pieces):
    """Would this quick step of a new part, for one of the pieces, leave some of his words undone?"""
    if not isinstance(step, dict) or not (step["do"] in NEW or isinstance(step, Whole) or step["do"] == "agent" and step.get("act") == "team"):
        return False
    if len(pieces) > 1:
        return True
    if step.get("act") in ("each", "build") or getattr(step, "kind", "") == "changes":
        return False                        # the part understood all of it together, as "which one finished and what changed?"
    # A time on a single calendar entry belongs to it.
    return shortcuts(goal, [goal]) != [goal] or step["do"] != "event" and qualified(goal)
