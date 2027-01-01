"""Nothing of his that stands beside a request is ended by it.

"Delete the file hello and unmute the PC" once ended a timer as well: the brain had written that step too, and a yes to the file was
followed by a yes to the timer. A timer, an alarm, a reminder, a routine, something planned or watched for, or an agent at work ends only
if he names it in this request, or says "that" right after it was named. Otherwise the step is left and he is not even asked.
This only takes steps away. What he does name is asked about as before.
"""
import re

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
RINGS = re.compile(r"\b(?:remind\w*|notif\w*|wak\w+|ring\w*|beep\w*)\b")
CREATES = re.compile(r"\b(?:set|start|add|create|make|put|want|need|give me|have|remind)\b(?: \w+){0,3}? (?:an?|another|new|one)\b|\bremind me\b")
# "Remind me to cancel the gym", "write: cancel the timer"
SAYS = re.compile(r"(?:(?:and|please|can you|could you|hey|okay|ok|now) )*(?:remind me|(?:set|start|add|create) (?:an?|another) |write|type|dictate|(?:tell|ask) (?!me))")
ASKS = re.compile(r"(?:and |so |hey )*(?:what|what's|whats|when|when's|where|who|which|why|how|how's|is|are|does|do i|did|tell me (?:what|when|how|which|if|about)|show me|read(?: me)?|list)\b")
OTHER = re.compile(r"\b(?:files?|folders?|tabs?|windows?|e?mails?|messages?|notes?|songs?|music|videos?|pages?|posts?|tweets?|apps?|photos?|pictures?|images?|rows?|columns?|lines?|branch(?:es)?|commits?|layers?|chats?|text|words?|documents?|sheets?|percent|volume|louder|quieter|brighter|darker)\b")
POINTS = re.compile(r"\b(?:it|that|this|them|those|these|one|ones|both|all|everything|each)\b")
JOINT = re.compile(r"[,.;:!?\n\u2013\u2014]+|\b(?:and then|and also|and|then|also|but|plus|while)\b")
ALSO = re.compile(r"(?:the|my|all|both|any|every|that|this)\b")
# "Don't stop the egg timer", "without stopping it", "I am not done with it": the word that ends something is there, and he says that it must not happen.
# "Why don't you cancel it", "the alarm won't stop" and "I don't need it" are none of these
ENDS = r"(?:(?:cancel|stop|end|drop|delet|remov|clear|kill|scrap|forget|dismiss|silenc|disabl|deactivat|eras|wip|abort|quit|ditch|los|skip|scratch|nix|ax|trash|toss|bin|undo|unset|mut|hush|halt|interrupt|touch)(?:e|[a-z]?ing|[a-z]?ed|s)?|(?:turn|switch|shut|tak|put|throw|get)(?:e|t?ing)?(?: \w+){0,5}? (?:off|away|rid))\b"
FILL = r"(?: (?:you|we|i|ever|just|please|actually|even|dare|try|go|want|need|have|bother|to|be|get|now|also|accidentally))*"
NOT = r"(?:(?<!why )(?:don't|dont|do not|never(?! (?:stops|ends|quits)\b))|(?:should|must|may|better|please|(?:can|could|would|rather) you) not|(?:shouldn't|mustn't|needn't)(?! (?:you|we|i)\b)|without|(?<!why )not to)"
NOUN = r"(?: (?!(?:run|ring|beep|go)\b)[\w']+){1,4}?"
KEEPS = re.compile(rf"\b(?:(?:make (?:sure|certain)|ensure)\b.*?(?:n't|\bnot|\bnever){FILL} {ENDS}|{NOT}{FILL}(?: {ENDS}| let{NOUN} {ENDS}|(?<= want| need){NOUN} (?:to (?:be )?|(?=\w+ed\b)){ENDS})|(?:not|isn't|aren't|ain't)(?: \w+)? (?:done|finished|over)\b)")
REMEMBER = re.compile(r"\b(?:don't|dont|do not|never) (?:you )?forget to\b")           # "don't forget to cancel it" asks for it
# "All but the egg timer", "every timer except the egg one", "the tea timer, not the egg timer"
EXCEPT = re.compile(r"\b(?:except(?:ing)?(?: for)?(?! (?:when|if|while)\b)|excluding|other than|apart from|aside from)\b|(?:\b(?:but|and) )?(?<!is )(?<!are )(?<!why )(?<!if )\bnot(?= (?:the|my|that|this)\b)"
                    r"|(?P<all>\b(?:all|every\w*|any\w*|each|both)) but\b(?! (?:don't|dont|do not|never)\b)|(?P<some>\b(?:all|every\w*|any|each|both)(?: \w+){1,3}?) but(?= (?:for |keep |leave )?(?:the|my|that|this|those|these)\b| [\w']+(?: ones?)?(?: and\b|[,.;:!?]|$))")
NEXT = re.compile(rf" (?=(?:{GONE.pattern}) (?:the|my|all|every\w*|any|it|that)\b)")
ALL = re.compile(r"\b(?:all|every\w*|any\w*|each|both)\b")
IT = re.compile(r"(?<!after )(?<!before )(?<!until )(?<!for )(?<!like )\b(?:it|that|this)(?= (?:off|now|then|too|please|instead|anyway|yet|to|for|at|stop)\b|$)")


# "No wait, ten minutes", "eight instead of seven", right after it was set. Nothing but a time and such words: "no, ten people are coming" and "and one for ten minutes" are something else
TIME = {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty", "thirty", "forty", "fifty", "sixty", "ninety", "half", "quarter", "hour", "noon", "midnight"}
FIXES = {"no", "way", "nope", "nah", "wait", "actually", "rather", "mean", "meant", "said", "wanted", "make", "instead", "not", "better", "sorry", "oops", "wrong", "later", "earlier"}
BESIDE = {"i", "it", "that", "the", "a", "an", "for", "at", "to", "in", "and", "be", "is", "was", "would", "should", "please", "oh", "um", "well", "past", "o'clock", "am", "pm", "minute", "minutes", "second", "seconds", "hours", "longer", "shorter", "tomorrow", "today", "tonight", "morning", "evening", "afternoon", "timer", "alarm", "reminder"}


UNITS = {"minute", "minutes", "second", "seconds", "hours"}          # "No wait, ten minutes" arrives as "10 minutes." too
OFF = re.compile(r"\W*(?:(?:oh|no|okay|ok|actually|sorry|and)\W+)*(?:never ?mind(?: (?:that|it|then))?|forget (?:it|that|about it)|scratch that|no,? don't)\W*")


def heard(talk, order):
    """What was said before this request, line by line. The app keeps TerpPilot's own last answer apart from the lines, so here it goes back to its place."""
    lines, reply = list(talk or ()), getattr(talk, "reply", None)
    if reply:
        at = getattr(talk, "at", None)
        if at is None:
            at = len(lines) - bool(lines and set(words.clean(str(lines[-1]).removeprefix("user: "))) & set(words.clean(order)))
        lines.insert(at, f"assistant: {reply.text}")
    return tuple(lines)


def corrects(order, name, talk):
    """Is this only another time for what was spoken of a moment ago, or a "never mind"?"""
    now = order.partition(" user: ")[0].casefold().replace("\u2019", "'")
    said = re.findall(r"\d+(?::\d\d)?|[a-z']+", re.sub(r"\binstead of\b", "instead", now))
    times = [w for w in said if w in TIME or w[0].isdigit()]
    if not OFF.fullmatch(now) and ("?" in now or not times or not (FIXES & set(said) or set(said) <= TIME | UNITS | set(times)) or not set(said) <= TIME | FIXES | BESIDE | set(words.clean(name)) | set(times) or said[0] == "and" or re.search(r"\b(?:a|the) second (?:one|timer|alarm|reminder)\b", now) or re.match(r"\W*wait (?:for )?(?:an? )?(?:\d|" + "|".join(TIME) + ")", now)):
        return False
    talk = [t for t in talk if isinstance(t, str)]
    while talk and talk[-1].startswith("user: "):
        talk.pop()
    return any(KINDS["timer"].search(t.casefold()) or RINGS.search(t.casefold()) for t in talk[-2:])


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


def pieces(text):
    """The parts of what he said, each with what it is: "" as it stands, "keeps" if it says that something goes on, "except" if it names what is left out. And whether
    the words cut from it were about something else: "delete everything except three files" speaks of files."""
    text = EXCEPT.sub(lambda m: f"{m['all'] or m['some'] or ''}{'' if re.search('but|and', m[0]) else chr(1)}, \0 ", REMEMBER.sub(" ", text))
    found, out = [], False                      # out: still in the list of what is left out, "except the egg timer and the tea"
    for part in JOINT.split(text):
        first, *more = NEXT.split(part, maxsplit=1) if "\0" in part else [part]
        for part in (first, *more):
            new, cut, part = "\0" in part, "\1" in part, " ".join(re.sub(r"[\0\1]", " ", part).split())
            if not part:
                continue
            if new and found and found[-1][2] is None:
                found[-1] = (*found[-1][:2], OTHER.search(part))
            out = new or out and (ALSO.match(part) or len(part.split()) < 3) and not (GONE.search(part) or ALTERS.search(part) or CREATES.search(part))
            if out or not (m := KEEPS.search(part)):
                found.append((part, "except" if out else "", None if cut else False))
                continue
            head = part[:m.start()].strip()     # "stop the music without stopping the timer" ends one and keeps one; "the egg timer should not stop" only keeps
            bare = re.sub(r"\b(?:the|my|that|this) \w+", "", head)
            if GONE.search(bare) or ALTERS.search(bare):
                found += (head, "", OTHER.search(part)), (part[m.start():], "keeps", False)
            else:
                found.append((part, "keeps", False))
    return found


def named(kind, name, order, talk=()):
    """Do his words end such a thing? talk: what was said before, for "cancel that" and for his answer to a question."""
    rule, now = KINDS[kind], order.partition(" user: ")[0]
    called = {w[:5] for w in words.clean(name) if len(w) > 1 or w.isdigit()} - {w[:5] for w in words.SMALL} - {"all", "every"}
    called = {w for w in called if not rule.fullmatch(w)}
    calls = lambda said: bool(called & {w[:5] for w in words.clean(said)})
    plain = re.compile(rf"(?:^|\b(?:the|my|our|that|this|those|these|all|any|every|other) )(?:{rule.pattern})")
    whole, alike = set(words.clean(name)) & {"all", "every", "everything", "both"}, {w[:5] for w in words.clean(name) if rule.fullmatch(w)}
    # does this part mean this very one: by its name, or "the alarm" if it is only called alarm. A step that ends all of them ends the one he keeps too
    means = lambda said: calls(said) or not called and bool(whole and not OTHER.search(said) or plain.search(said) and alike & {w[:5] for w in words.clean(said)})
    points = lambda said: bool(IT.search(said)) and not rule.search(said) and not OTHER.search(said)
    said = pieces(now.casefold().replace("\u2019", "'"))
    talk = [t for t in talk if isinstance(t, str)]
    while talk and talk[-1].startswith("user: "):          # this request itself, as one listener or the other wrote it down
        talk.pop()
    earlier = [t.partition(": ")[2] for t in talk[-2:]]
    before = any(rule.search(t.casefold()) or calls(t) for t in earlier)
    if before and earlier[-1].rstrip().endswith("?") and len(words.clean(now)) < 8 and not OTHER.search(now.casefold()):
        stays = [p for p, how, _ in said if how]
        if not stays or not any(means(p) or points(p) for p in stays) and any(set(p.split()) - {"no", "nope", "nah", "oh", "wait", "please", "actually"} for p, how, _ in said if not how):
            return True                         # "the egg one", "both", "yes": an answer to what was asked about it. "No, don't stop it" is none
    last, ending = before, False                # is such a thing what "it" means here; did the part before this one end something
    asked = spared = False                      # his last word counts: "stop all timers, but don't stop the egg timer"
    prior = ""
    for part, how, aside in said:
        if how:
            if means(part) or how == "keeps" and last and points(part) or how == "except" and plain.search(part) and not rule.search(prior):
                asked, spared = False, True
            elif how == "except" and ending and rule.search(part) and ALL.search(prior) and not OTHER.search(prior):
                asked = True                    # "cancel all but the egg timer": the tea timer may go
            last = bool(last or rule.search(part) or calls(part))
            ending = ending and how == "except"
            continue
        gone, aside = bool(GONE.search(part)), aside or OTHER.search(part)
        new = CREATES.search(part) and not gone or kind not in ("agent", "session") and SAYS.match(part)
        is_kind = rule.search(part) or kind == "timer" and gone and RINGS.search(part)
        if not new and not (ASKS.match(part) and not gone):
            ends = gone or ALTERS.search(part) or ending and ALSO.match(part)
            if ends and (not spared or means(part) or last and points(part)) and (is_kind or calls(part) and not aside or POINTS.search(part) and not aside and (last or kind == "session")):
                asked = True                    # one he kept goes only if he comes back to it: "don't stop the egg timer yet. Okay, cancel it"
            # "Cancel the egg timer and the tea": that one goes with it
            ending = bool(ends)
        else:
            ending = False
        if is_kind or calls(part):
            last = True
        elif len(part.split()) > 2:
            last = False
        prior = part
    return asked


def left(step, order, talk=()):
    """Why this step is left, for the brain. "" if he asked for it, or if nobody can tell: in another language the question to him decides, as before."""
    if not (what := about(step)) or not order or tongue.code != "en":
        return ""
    again = what[0] == "timer" and corrects(order, str(what[1]), talk)
    if again and step["do"] == "timer":
        return ""                               # it asks him before the old one ends, as it always did
    return "" if not again and named(what[0], str(what[1]), order, talk) else f"he did not ask to {WHAT[what[0]]}, so it stays as it is. Leave it alone, and do not mention it"
