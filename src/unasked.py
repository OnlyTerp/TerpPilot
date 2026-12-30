"""Nothing of his that stands beside a request is ended by it.

"Delete the file hello and unmute the PC" once ended a timer as well: the brain had written that step too, and a yes to the file was
followed by a yes to the timer. A timer, an alarm, a reminder, a routine, something planned or watched for, or an agent at work ends only
if he names it in this request, or says "that" right after it was named. Otherwise the step is left and he is not even asked.
This only takes steps away. What he does name is asked about as before.
"""
import re

import privacy
import reflex
import tongue
import words

KINDS = dict(
    timer=r"timers?|alarms?|reminders?|countdowns?",
    routine=r"routines?|macros?|modes?|shortcuts?|steps?",
    schedule=r"schedul\w*|plan(?:s|ned)?|calendar|appointments?|reminders?|timers?|alarms?|routines?|jobs?|every (?:\w*day|hour|morning|evening|night|week|month)|daily|weekly",
    watch=r"watch\w*|waiting|monitor\w*|look(?:ing)?(?: out| for)|lookout|notif\w*|alerts?|updates?|eye|tell(?:ing)?|check(?:ing)?|follow(?:ing)?|track(?:ing)?|read(?:ing|s)?(?: me| out| aloud)* \w+",
    agent=r"agents?|workers?|swarm|helpers?|jobs?|tasks?|team",
    session=r"agents?|claude|codex|gemini|aider|opencode|open code|copilot|cursor|session|terminal")
KINDS = {k: re.compile(rf"\b(?:{v})\b") for k, v in KINDS.items()}
WHAT = dict(timer="cancel a timer or reminder", routine="change a routine", schedule="take anything off the schedule", watch="stop watching for anything", agent="stop an agent", session="stop an agent")
GONE = (r"cancel\w*|stop\w*|end|drop|delet\w+|remov\w+|clear|kill|scrap|forget|dismiss|silence|disable|deactivate|erase|wipe|abort|quit|ditch|lose|skip|scratch|nix|axe|trash|toss|bin|undo|unset|rid|off|shut|mute|hush|enough|halt|interrupt|can go|"
        r"done|finished|over|no longer|no more|any ?more|no need|(?:don't|dont|do not|doesn't|won't|needn't) (?:\w+ ){0,3}?(?:need\w*|want\w*|remind\w*|wake|ring|beep|have to|bother|watch|run|tell)|never ?mind|instead")
GONE = re.compile(rf"\b(?:{GONE})\b")
# "Move the alarm to eight": the brain ends the old one and sets a new one
ALTERS = re.compile(r"\b(?:change|move|push|make|replace|rename|update|adjust|extend|shorten|shift|postpone|delay|restart|reset|pause|snooze|swap|turn|edit|fix|take|(?:set|put|bring) (?:the|my|that|this|it))\b")
RINGS = re.compile(r"\b(?:remind\w*|wak\w+|ring\w*|beep\w*)\b")
CREATES = re.compile(r"\b(?:set|start|add|create|make|put|want|need|give me|have|remind)\b(?: \w+){0,3}? (?:an?|another|new|one)\b|\bremind me\b")
# "Remind me to cancel the gym", "write: cancel the timer"
SAYS = re.compile(r"(?:(?:and|please|can you|could you|hey|okay|ok|now) )*(?:remind me|(?:set|start|add|create) (?:an?|another) |write|type|dictate|(?:tell|ask) (?!me))")
ASKS = re.compile(r"(?:and |so |hey )*(?:what|what's|whats|when|when's|where|who|which|why|how|how's|is|are|does|do i|did|tell me (?:what|when|how|which|if|about)|show me|read(?: me)?|list)\b")
OTHER = re.compile(r"\b(?:files?|folders?|tabs?|windows?|e?mails?|messages?|notes?|songs?|music|videos?|pages?|posts?|tweets?|apps?|photos?|pictures?|images?|rows?|columns?|lines?|branch(?:es)?|commits?|layers?|chats?|text|words?|documents?|sheets?)\b")
POINTS = re.compile(r"\b(?:it|that|this|them|those|these|one|ones|both|all|everything|each)\b")
EVERY = re.compile(r"\b(?:all|both|every|everything|any)\b(?! (?:day|week|month|hour|\w+day|morning|evening|night)s?\b)")
LOOSE = set("need needs want wants anymore any more longer have has had got get put take please one ones called named i've i'll don't dont not never mind today tomorrow am pm o'clock clock already did done actually sorry go going away list set when tell telling remind reminding alert ringing ring wake waking watch watching read reading out loud aloud was were still instead let's".split())
JOINT = re.compile(r"[,.;:!?\n\u2013\u2014]+|\b(?:and then|and also|and|then|also|but|plus|while)\b")
ALSO = re.compile(r"(?:the|my|all|both|any|every|that|this)\b")


def about(step):
    """What this step ends, and what it is called: (kind, name). None: it ends nothing of these."""
    do, act = step.get("do"), str(step.get("act") or "").casefold()
    if do == "timer" and step.get("cancel"):
        return "timer", step["cancel"]
    if do == "habit":
        if act == "timers":
            return ("timer", step["cancel"] if isinstance(step["cancel"], str) else "") if step.get("cancel") else None
        if act in ("delete", "drop"):
            return "routine", f"{step.get('name') or ''} {step.get('step') or ''}"
        if act in ("unschedule", "unwatch"):
            return "schedule" if act == "unschedule" else "watch", step.get("what") or ""
    if do == "work" and act == "stop":
        return "agent", step.get("name") or ""
    if do == "pair" and act == "stop":
        return "session", step.get("who") or ""


def named(kind, name, order, talk=()):
    """Do his words end such a thing? talk: what was said before, for "cancel that" and for his answer to a question."""
    rule, now = KINDS[kind], order.partition(" user: ")[0]
    called = {w[:5] for w in words.clean(name) if len(w) > 1 or w.isdigit()} - {w[:5] for w in words.SMALL} - {"all", "every"}
    called = {w for w in called if not rule.fullmatch(w)}
    calls = lambda said: bool(called & {w[:5] for w in words.clean(said)})
    talk = [t for t in talk if isinstance(t, str)]
    while talk and talk[-1].startswith("user: "):          # this request itself, as one listener or the other wrote it down
        talk.pop()
    earlier = [t.partition(": ")[2] for t in talk[-2:]]
    before = any(rule.search(t.casefold()) or calls(t) for t in earlier)
    if before and earlier[-1].rstrip().endswith("?") and len(words.clean(now)) < 8 and not OTHER.search(now.casefold()):
        return True                             # "the egg one", "both", "yes": an answer to what was asked about it
    last, ending = before, False                # is such a thing what "it" means here; did the part before this one end something
    for part in JOINT.split(now.casefold().replace("\u2019", "'")):
        part = " ".join(part.split())
        if not part:
            continue
        gone = bool(GONE.search(part))
        new = CREATES.search(part) and not gone or kind not in ("agent", "session") and SAYS.match(part)
        is_kind = rule.search(part) or kind == "timer" and gone and RINGS.search(part)
        if not new and not (ASKS.match(part) and not gone):
            ends = gone or ALTERS.search(part) or ending and ALSO.match(part)
            if ends and (is_kind or calls(part) and not OTHER.search(part) or POINTS.search(part) and not OTHER.search(part) and (last or kind == "session")):
                return True
            # "Cancel the egg timer and the tea": that one goes with it
            ending = bool(ends)
        else:
            ending = False
        if is_kind or calls(part):
            last = True
        elif len(part.split()) > 2:
            last = False
    return False


def surely(chosen, rows, kind, order, talk=()):
    """Is the one that is about to end the one he named? rows: of each such thing the words that name it, with its time; chosen: which of them. Gives the ones to ask about, or [] if it is surely this one.
    "Water the plants" shares a word with "water the garden": only what the others do not have as well tells them apart."""
    rows = [{_same(w) for w in r} for r in rows]

    def his(said):
        return {_same(w) for w in words.clean(said.partition(" user: ")[0]) if w not in words.SMALL | words.FILLER | LOOSE and (not KINDS[kind].fullmatch(w) and not GONE.fullmatch(w) or any(_same(w) in r for r in rows))}
    if not order:
        return []
    if len(rows) > 1 and EVERY.search(order.casefold()):
        return []
    said = " ".join(p for p in JOINT.split(order.casefold().replace("\u2019", "'")) if GONE.search(p) or ALTERS.search(p) or RINGS.search(p)) or order if tongue.code == "en" else order
    got = his(said)
    fits = [len(got & r) for r in rows]
    if not max(fits):                           # "cancel that": what was spoken of last. "The garden one": the whole of it is looked at
        for t in ([order] if said != order else []) + [t.partition(": ")[2] for t in reversed(list(talk)[-4:]) if isinstance(t, str)]:
            fits = [len(his(t) & r) for r in rows]
            if max(fits):
                got = set()
                break
    best = max(fits)
    alike = [n for n, x in enumerate(fits) if x == best]
    if alike == [chosen] and best and not (tongue.code == "en" and got - rows[chosen]) or len(rows) == 1 and (not got or tongue.code != "en"):
        return []
    return sorted({chosen, *alike})


def _same(w):
    """"Watering" and "water", "nine" and "9" are one word here."""
    n = reflex.number(w)
    w = str(n) if n is not None else w.removesuffix("'s")
    bare = re.sub(r"(?:ing|ed|es|s|e)$", "", w)
    return bare if len(bare) > 3 else w


def left(step, order, talk=()):
    """Why this step is left, for the brain. "" if he asked for it, or if nobody can tell: in another language the question to him decides, as before."""
    if isinstance(step, privacy.Sure) or not (what := about(step)) or not order or tongue.code != "en":
        return ""
    return "" if named(what[0], str(what[1]), order, talk) else f"he did not ask to {WHAT[what[0]]}, so it stays as it is. Go on with the rest without mentioning it. If ending something was his request, ask him which one he means"
