"""Nothing of his that stands beside a request is ended by it.

"Delete the file hello and unmute the PC" once ended a timer as well: the brain had written that step too, and a yes to the file was
followed by a yes to the timer. A timer, an alarm, a reminder, a routine, something planned or watched for, or an agent at work ends only
if he names it in this request, or says "that" right after it was named. Otherwise the step is left and he is not even asked.
This only takes steps away. What he does name is asked about as before.

That holds in English, where the words are known well enough to leave a step. In every other language, and where two are mixed, there are
three answers: he named it, by [xx.running] of the language files; he did not, which only a plainly English sentence can show; or it is
not certain. Then he is asked, in his language: the step is neither left without a word nor done without one.

Whether it is the right one of them is the second half of the same check, surely(): he said "water the plants", and the step says the garden.
Where that is not sure, one question names them (habits.py other_one), before any card and before the step.
"""
import functools
import re

import privacy
import reflex
import tongue
import words

KINDS = dict(
    timer=r"timers?|alarms?|reminders?|countdowns?",
    routine=r"routines?|macros?|modes?|shortcuts?|steps?",
    schedule=r"(?:un)?schedul\w*|plan(?:s|ned)?|calendar|appointments?|reminders?|timers?|alarms?|routines?|jobs?|every (?:\w*day|hour|morning|evening|night|week|month)|daily|weekly",
    watch=r"(?:un)?watch\w*|waiting|monitor\w*|look(?:ing)?(?: out| for)|lookout|notif\w*|alerts?|updates?|eye|tell(?:ing)?|check(?:ing)?|follow(?:ing)?|track(?:ing)?|read(?:ing|s)?(?: me| out| aloud)* \w+",
    agent=r"agents?|workers?|swarm|helpers?|jobs?|tasks?|team",
    session=r"agents?|claude|codex|gemini|aider|opencode|open code|copilot|cursor|session|terminal")
KINDS = {k: re.compile(rf"\b(?:{v})\b") for k, v in KINDS.items()}
WHAT = dict(timer="cancel a timer or reminder", routine="change a routine", schedule="take anything off the schedule", watch="stop watching for anything", agent="stop an agent", session="stop an agent")
GONE = (r"cancel\w*|stop\w*|end|drop|delet\w+|remov\w+|clear|kill|scrap|forget|dismiss|silence|disable|deactivate|erase|wipe|abort|quit|ditch|lose|skip|scratch|nix|axe|trash|toss|bin|undo|unset|rid|off|shut|mute|hush|enough|halt|interrupt|unschedul\w*|unwatch\w*|can go|"
        r"done|finished|over|no longer|no more|any ?more|no need|(?:don't|dont|do not|doesn't|won't|needn't) (?:\w+ ){0,3}?(?:need\w*|want\w*|remind\w*|wake|ring|beep|have to|bother|watch|run|tell)|never ?mind|instead")
GONE = re.compile(rf"\b(?:{GONE})\b")
# "Move the alarm to eight": the brain ends the old one and sets a new one
ALTERS = re.compile(r"\b(?:change|move|push|make|replace|rename|update|adjust|extend|shorten|shift|postpone|delay|restart|reset|pause|snooze|swap|turn|edit|fix|take|(?:set|put|bring) (?:the|my|that|this|it))\b")
RINGS = re.compile(r"\b(?:remind\w*|notify\w*|wak\w+|ring\w*|beep\w*)\b")
CREATES = re.compile(r"\b(?:set|start|add|create|make|put|want|need|give me|have|remind)\b(?: \w+){0,3}? (?:an?|another|new|one)\b|\bremind me\b")
# "Remind me to cancel the gym", "write: cancel the timer"
SAYS = re.compile(r"(?:(?:and|please|can you|could you|hey|okay|ok|now) )*(?:remind me|(?:set|start|add|create) (?:an?|another) |write|type|dictate|(?:tell|ask) (?!me))")
ASKS = re.compile(r"(?:and |so |hey )*(?:what|what's|whats|when|when's|where|who|which|why|how|how's|is|are|does|do i|did|tell me (?:what|when|how|which|if|about)|show me|read(?: me)?|list)\b")
OTHER = re.compile(r"\b(?:files?|folders?|tabs?|windows?|e?mails?|messages?|notes?|songs?|music|videos?|pages?|posts?|tweets?|apps?|photos?|pictures?|images?|screenshots?|rows?|columns?|lines?|branch(?:es)?|commits?|layers?|chats?|text|words?|documents?|sheets?|percent|volume|louder|quieter|brighter|darker)\b")
POINTS = re.compile(r"\b(?:it|that|this|them|those|these|one|ones|both|all|everything|each)\b")
EVERY = re.compile(r"\b(?:all|both|every|everything|any)\b(?! (?:day|week|month|hour|\w+day|morning|evening|night)s?\b)")
LOOSE = set("need needs want wants anymore any more longer have has had got get put take please one ones called named i've i'll don't dont not never mind today tomorrow am pm o'clock clock already did done actually sorry go going away list set when tell telling remind reminding alert ringing ring running current active list wake waking watch watching read reading out loud aloud was were still instead let's".split())
JOINT = re.compile(r"[,.;:!?\n\u2013\u2014]+|\b(?:and then|and also|and|then|also|but|plus|while)\b")
ALSO = re.compile(r"(?:the|my|all|both|any|every|that|this)\b")


# "No wait, ten minutes", "eight instead of seven", right after it was set. Nothing but a time and such words: "no, ten people are coming" and "and one for ten minutes" are something else
TIME = {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty", "thirty", "forty", "fifty", "sixty", "ninety", "half", "quarter", "hour", "noon", "midnight"}
FIXES = {"no", "way", "nope", "nah", "wait", "actually", "rather", "mean", "meant", "said", "wanted", "make", "instead", "not", "better", "sorry", "oops", "wrong", "later", "earlier"}
BESIDE = {"i", "it", "that", "the", "a", "an", "for", "at", "to", "in", "and", "be", "is", "was", "would", "should", "please", "oh", "um", "well", "past", "o'clock", "am", "pm", "minute", "minutes", "second", "seconds", "hours", "longer", "shorter", "tomorrow", "today", "tonight", "morning", "evening", "afternoon", "timer", "alarm", "reminder"}


# "Change the timer to 70 minutes", "make the tea timer 70": what it is to be from now on, and no name of another one
LENGTH = re.compile(rf"(?:\b(?:to|for|until)|(?<=\btimer)|(?<=\balarm)|(?<=\breminder)|(?<=\bcountdown)|(?<=\bmake it)|(?<=\bmake that)|(?<=\bmake this))(?: (?:be|about|an?|{'|'.join(sorted(TIME))}|\d[\d:.]*|minutes?|mins?|seconds?|secs?|hours?|hrs?|o'clock|am|pm|please|instead|now|from))+\s*$")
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
    talk, mine = [t for t in talk if isinstance(t, str)], set(words.clean(now))
    while talk and talk[-1].startswith("user: ") and (set(words.clean(talk[-1][6:])) <= mine or not KINDS["timer"].search(talk[-1].casefold())):          # this request itself. The one before it may have got no answer yet
        talk.pop()
    return any(KINDS["timer"].search(t.casefold()) or RINGS.search(t.casefold()) for t in talk[-4:])         # a request of two parts leaves more than one line, and nothing ends without his yes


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
    last, ending, doubtful = before, False, False          # is such a thing what "it" means here; did the part before this one end something
    for part in JOINT.split(now.casefold().replace("\u2019", "'")):
        part = " ".join(part.split())
        if not part:
            continue
        gone = bool(GONE.search(part))
        new = CREATES.search(part) and not gone or kind not in ("agent", "session") and SAYS.match(part)
        is_kind = rule.search(part) or kind == "timer" and gone and RINGS.search(part)
        if not new and not (ASKS.match(part) and not GONE.search(re.sub(r"\b(?:done|finished|over)\b", " ", part))):
            ends = gone or kind != "session" and ALTERS.search(part) or ending and ALSO.match(part)
            if ends and (is_kind or calls(part) and not OTHER.search(part) or POINTS.search(part) and not OTHER.search(part) and last):
                return True
            if ends and kind == "session" and POINTS.search(part) and not OTHER.search(part):
                doubtful = True                 # "stop it" can be his own words to TerpPilot as much as an agent nobody named
            if gone and last and kind == "session" and not OTHER.search(part):
                return True                     # "Claude, stop what you're doing"
            # "Cancel the egg timer and the tea": that one goes with it
            ending = bool(ends)
        else:
            ending = False
        if is_kind or calls(part):
            last = True
        elif len(part.split()) > 2:
            last = False
    return None if doubtful else False


def surely(chosen, rows, kind, order, talk=()):
    """Is the one that is about to end the one he named? rows: of each such thing its name, and what else he may call it by, such as its time; chosen: which of them.
    Gives the ones to ask about, or [] if it is surely this one. "Water the plants" shares a word with "water the garden": only what the others do not have as well tells them apart."""
    order = order.partition(" user: ")[0]
    if len(rows) > 1 and EVERY.search(order.casefold()):
        return []
    before = [t.partition(": ")[2] for t in reversed(list(talk)[-4:]) if isinstance(t, str)]
    of = language(order)[0]
    if of == "en" and kind == "timer":
        if len(rows) == 1 and all(w in TIME | UNITS | FIXES | BESIDE or w[0].isdigit() for w in words.clean(order)):
            return []                           # "No, 70 minutes": there is only this one
        order = ", ".join(LENGTH.sub(" ", p) if ALTERS.search(p) else p for p in JOINT.split(order.casefold().replace("\u2019", "'")))
    if of == "en":
        rows = [{_same(w) for x in r for w in words.clean(x)} for r in rows]

        def his(said):
            return {_same(w) for w in words.clean(said) if w not in words.SMALL | words.FILLER | LOOSE and (not KINDS[kind].fullmatch(w) and not GONE.fullmatch(w) and not (kind == "timer" and ALTERS.fullmatch(w)) or any(_same(w) in r for r in rows))}
        said = " ".join(p for p in JOINT.split(order.casefold().replace("\u2019", "'")) if GONE.search(p) or ALTERS.search(p) or RINGS.search(p)) or order
        strange = his(said)
        count = lambda t: [len(his(t) & r) for r in rows]
    else:
        said = order
        strange = stray(kind, order, of)
        count = lambda t: [_shared(r, t, of) for r in rows]
    fits = count(said)
    if not max(fits):                           # "cancel that": what was spoken of last. "The garden one": the whole of it is looked at
        for t in ([order] if said != order else []) + ([] if of != "en" and strange else before):
            if max(fits := count(t)):
                strange = set()
                break
    best = max(fits)
    alike = [n for n, x in enumerate(fits) if x == best]
    if alike == [chosen] and best and not (of == "en" and strange - rows[chosen]) or len(rows) == 1 and not strange:
        return []
    return sorted({chosen, *alike})


def _same(w):
    """"Watering" and "water", "nine" and "9" are one word here."""
    n = reflex.number(w)
    w = str(n) if n is not None else w.removesuffix("'s")
    bare = re.sub(r"(?:ing|ed|es|s|e)$", "", w)
    return bare if len(bare) > 3 else w


def _shared(row, said, of):
    """How much of its name he said, in a language that bends its words or writes them together: "Teetimer" has "tee" in it."""
    text, name = " " + tongue.plain(said) + " ", tongue.plain(row[0]).split()
    if tongue.known(of).packed:
        flat, latin, name = text.replace(" ", ""), [w for w in name if len(w) > 1], "".join(w for w in name if len(w) == 1)
        return sum(name[i:i + 2] in flat for i in range(len(name) - 1)) + (len(name) == 1 and name in flat) + sum(w[:5] in text for w in latin) + any(f" {w} " in text for w in tongue.plain(row[1]).split() if w.isdigit())
    known = spoken(of) | words.SMALL
    return sum(w[:5] in text if len(w) > 2 else f" {w} " in text for w in name if w not in known) + any(f" {w} " in text for w in tongue.plain(row[1]).split() if w.isdigit())


def stray(kind, order, of):
    """What in his words may be the name of another thing: neither the ending of it, nor the kind, nor a little word of that language."""
    out = set()
    for part in (q for p in re.split(r"[,.;:!?\n\u2013\u2014]+", tongue.tidy(HOOKED.sub(r"\1", order))) for q in split(of, tongue.plain(p) + " ")):
        if not any(r.search(part) for r in (rule(of, "over"), rule(of, "gone"), LOANED)):
            continue
        for r in (rule(of, "over"), rule(of, "gone"), LOANED):          # "zet ... uit": what stands between is what it is about
            part = r.sub(lambda m: f" {' '.join(m[0].split()[1:-1])} ", part)
        for r in (rule(of, "agent" if kind == "session" else kind), LOANS[kind], around(of), rule(of, "loose")):
            part = r.sub(" ", part)
        out |= {w for w in part.split() if w not in spoken(of) and w not in words.SMALL | words.FILLER | LOOSE and not w.isdigit() and (len(w) > 2 or tongue.known(of).packed)}
    return out


# English words that developers put into any language, and that mean the same there
LOANED = re.compile(r"\b(?:cancel\w*|stop\w*|delet\w*|remov\w*|kill\w*|drop\w*|clear\w*|abort\w*|disabl\w*|quit\w*|dismiss\w*|turn\w* off|shut\w* down|get rid|unschedul\w*|unwatch\w*|paus\w*|halt\w*|terminat\w*|eras\w*|interrupt\w*|skip\w*|take\w* (?:out|off))\b")
HOOKED = re.compile(r"(?i)\b(cancel|stop|kill|delete|remove|abort|disable|skip|drop|clear|halt|pause|terminate|unwatch|unschedule|take)[:'\u2019-](?=\w)")          # "stop:a", "kill-aj", "cancel'ez"
LOANS = dict(timer=r"timers?|alarms?|reminders?", routine=r"routines?|macros?|modes?|steps?", schedule=r"schedul\w*|calendar|cron\w*", watch=r"(?:un)?watch\w*|monitor\w*", agent=r"agents?|workers?|bots?",
             session=r"agents?|claude|codex|gemini|aider|opencode|copilot|cursor|session|terminal|\u043a\u043b\u043e\u0443?\u0434|\u03ba\u03bb\u03bf\u03bd\u03c4|\u05e7\u05dc\u05d5\u05d3|\u0643\u0644\u0648\u062f|\u30af \u30ed \u30fc \u30c9|\ud074\ub85c\ub4dc|\u514b \u52b3 \u5fb7")
LOANS = {k: re.compile(rf"\b(?:{v})\b") for k, v in LOANS.items()}
# "Stop" with a no in the ending, or behind the verb: "durdurma", "\uba48\ucd94\uc9c0 \ub9c8", "\u6b62\u3081\u306a\u3044\u3067"
UNDONE = dict(tr=r"\b(?:durdurma|silme|kaldirma|kapatma|bitirme|birakma|cikarma|unutma|etme|elleme)(?:yin\w*|sana|sin)?\b", ko=r"\w\uc9c0 (?:\ub9c8|\ub9d0|\uc54a)\w*", ja="\u306a \u3044 \u3067|\u306a \u304f \u3066|\u305a \u306b|\u305f \u307e \u307e", zh="\u522b (?:\u52a8|\u505c|\u5220|\u5173|\u78b0)")
UNDONE = {k: re.compile(v) for k, v in UNDONE.items()}
# Where one thing ends and the next begins without an "and": \u6b62\u3081\u3066, \ub044\uace0, kapat\u0131p
CHAINS = dict(ja=r"\u305d \u3057 \u3066 |\u305d \u308c \u304b \u3089 |\u3042 \u3068 (?=\S)|(?<=\S )[\u3066\u3067] (?=\S)(?!\u304f|\u3044|\u3042|\u307b|\u3082|\u3057\u307e|\u3057 \u307e|\u4e0b|\u306d|\u3088|\u307f|\u304a|\u5927|\u3059)", ko=r"(?<=\w)\uace0 (?!\uc788|\uc2f6)", tr=r"(?<=\w)[iu\u0131\u00fc]p ", zh="\u7136 \u540e|\u518d |\u5e76 |\u540c \u65f6|\u987a \u4fbf|\u63a5 \u7740", th="\u0e41 \u0e25 \u0e49 \u0e27 (?=\\S)")
CHAINS = {k: re.compile(v) for k, v in CHAINS.items()}
DECLINE = {"cs", "sk", "pl", "hr", "bg", "ru", "uk", "hu", "fi", "tr", "ro", "el"}          # the end of a name changes with its place in the sentence
FRONTS = dict(ar="(?:\u0648|\u0641)?(?:\u0647\u0627\u0644|\u0628\u0627\u0644|\u0644\u0644|\u0627\u0644|\u0628|\u0644|\u0643)?", he="[\u05d5\u05d4\u05d1\u05dc\u05de\u05e9\u05db]{0,3}")          # what is written together with the word behind it


@functools.lru_cache(None)
def rule(of, kind):
    """One list of [xx.running] as a rule, for plain() text. * is any ending or beginning, ... is anything in between, ^ stands before what only counts at the beginning."""
    def bit(b):
        if b == "\u2026":
            return r"\b.*?\b"
        if b.startswith("*"):                   # "Nudeltimer", "Eierwecker"
            return r"\w*" + bit(b[1:])
        said, end = tongue.plain(b), r"\w*" * b.endswith("*")
        if end and len(last := said.rpartition(" ")[2]) < 4:             # a short word keeps its accents, a longer one with the same beginning does not
            return f"(?:{re.escape(said)}|{re.escape(said[:len(said) - len(last)] + tongue.fold(last + 'xxxx')[:len(last)])}){end}"
        return "^" * b.startswith("^") + re.escape(said) + end
    ways = [re.sub(r" ?(\\b\.\*\?\\b) ?", r"\1", " ".join(map(bit, p.replace("\u2026", " \u2026 ").split())))
            for x in tongue.ALL.get(of, {}).get("running", {}).get(kind, ()) for p in tongue.spread(tongue.tidy(x.replace("...", "\u2026")))]
    return re.compile(rf"\b{FRONTS.get(of, '')}(?:{'|'.join(sorted(ways, key=len, reverse=True)) or '(?!)'})\b")


@functools.lru_cache(None)
def around(of):
    """What may stand beside it and says nothing of another thing: politeness, articles, "that one"."""
    d = tongue.ALL[of]
    some = [y for k in ("please", "the", "points", "yes", "sounds", "and", "calls", "openers", "closers", "opens", "amid", "heads", "tails") for x in d.get(k, ()) for y in tongue.spread(x)]
    return re.compile(rf"\b(?:{rule(of, 'it').pattern}|{tongue.either(some)}|terp|terppilot|hey|ok|okay|please|the|my|just|all|it|ai|now|background)\b")


@functools.lru_cache(None)
def spoken(of):
    """Single words by which one tells this language from the others."""
    d = tongue.ALL[of]
    some = (y for k in ("orders", "asks", "tells", "the", "and", "please", "points", "yes", "no", "more") for x in d.get(k, ()) for y in tongue.spread(x))
    return frozenset(w for y in some for w in tongue.plain(y).split()) | frozenset(w for x in d.get("running", {}).values() for y in x for z in tongue.spread(y) if not re.search(r"\*|\.\.\.", z) for w in tongue.plain(z).split())


# Enough English to tell a sentence of it from one that only has "timer", "cancel" and "music" in it
ENGLISH = words.COMMON | set("""a after again ago all almost alone along already also always and another any anything anyway around as ask away back bad because been before begin behind being below best better between both bring but by
call called came cancel change check choose clear click clean close come copy create cut days delete did didn't different disable doing don't done double down draft drag draw drop each early eight either eleven else empty end enough even
evening ever every everything except export few fifteen file files fill final fine finish first five folder forty forget forever forward four free friday front full gets getting gives giving goes gone good got great had half hand hang happen
have having hear help hide high hold home hour hours how if import inside instead into just keep kill kind know known last late later least leave left less let lets like line list listen little load lock long longer look lose loud low
lower mail make many mark maybe meeting message messages mic microphone middle minimize minute minutes monday more morning most move much music mute never new next night nine nobody none not note notes nothing number of off old once only
onto other our out over own page part paste pause people person photo picture pictures pin place plan point post press previous print problem project pull push put quick quiet quit read ready really remind reminder remove rename reopen
reply report restart run running same saturday save say screen screenshot scroll search second seconds see select send sent set seven share she short should since six size slow small someone something song soon sort sound space start
started stay step still stop such sunday switch tab tabs take talk tell ten text than their these thing things think thirty those three through thursday till time timer times tired today together tomorrow tonight too top toss track trash tuesday
turn turned twelve twenty twice two type under undo until unmute upload us use very video videos view volume wait wake was watch way wednesday week weekend well went when where which while whole why window windows without won't word words
work working write wrong yesterday yet zoom agent agents alarm alarms app apps book browser building builds button calendar chat code coding commit computer data desktop document documents download downloads editor email emails error
errors failed fails game icon image internet keyboard laptop link links meetings mode monitor mouse office pc phone playlist printer program reminders routine routines schedule server settings sheet site spreadsheet stream terminal test tests worker
skip notepad mind meant oops actually nope nah sorry rather earlier
i'll i've he's she's they're you're we'll that's there's let's isn't doesn't can't cannot wasn't aren't haven't hasn't wouldn't couldn't shouldn't won't what're who's where's how's it'll gonna wanna gotta lemme""".split())


@functools.lru_cache(None)
def small():
    """The little words of all the other languages: one of them in an English sentence shows that two are mixed."""
    return frozenset(w for d in tongue.ALL.values() for k in ("the", "and", "points", "asks") for x in d.get(k, ()) for y in tongue.spread(x) for w in tongue.plain(y).split())


def plainly(text):
    """The words that are not English, and how many there are in all. What stands in quotes is a name."""
    said = [w for w in words.clean(re.sub(r"[\"\u201c\u201d\u201e\u00ab\u00bb][^\"\u201c\u201d\u201e\u00ab\u00bb]*[\"\u201c\u201d\u201f\u00ab\u00bb]", " ", re.sub(r"(?i)\bnever mind\b", "never", text))) if not w.isdigit()]          # "mind" alone is Danish for "remind"
    known = lambda w: w in ENGLISH or any(w.endswith(x) and (w[:-len(x)] in ENGLISH or w[:-len(x)] + "e" in ENGLISH) for x in ("s", "ed", "ing", "'s", "ly", "er"))
    return [w for w in said if not known(w)], len(said)


def language(text):
    """In which language is this sentence, and is it certain that it is plain English? Only asked about a step that he may not have wanted."""
    odd, many = plainly(text)
    if not re.search(r"[^\W\d_a-zA-Z]", text) and len(odd) <= max(1, many * (.4 if tongue.code == "en" else .25)) and (many > 2 or not odd):
        # One strange word is a name in English, and in another language perhaps the verb: "stream mode routine verwijderen".
        return "en", not odd or tongue.code == "en" and not any(w in small() or any(rule(c, k).fullmatch(w) for c in tongue.ALL for k in ("gone", "over")) for w in map(tongue.fold, odd))
    said = [w for w in tongue.plain(text).split() if w not in ENGLISH and not LOANED.fullmatch(w)]
    own = lambda c: sum(w in spoken(c) for w in said) + sum(bool(rule(c, k).search(" ".join(said))) for k in ("gone", "over"))
    if tongue.code != "en" and (own(tongue.code) or not re.search(r"[^\W\d_a-zA-Z]", text)):
        return tongue.code, False
    n, c = max((own(c), c) for c in tongue.ALL)
    return (c, False) if n else (tongue.code, False)


def split(of, part):
    """One thing after the other, at the "and" between them, unless that is a piece of the verb: "st\u00e4nga av"."""
    held = [m.span() for r in (rule(of, "over"), rule(of, "gone")) for m in r.finditer(part)]
    out, at = [], 0
    joint = "and|then" if of == "ja" else f"{tongue.known(of).join.pattern}|and|then"          # the Japanese "and" is an ending that nearly every order has
    for m in re.finditer(rf"\b(?:{joint})\b" + (f"|{CHAINS[of].pattern}" if of in CHAINS else ""), part):
        if not any(a < m.end() and m.start() < b for a, b in held):
            out.append(part[at:m.start()])
            at = m.end()
    return [x.strip() for x in (*out, part[at:]) if x.strip()]


def taken(kind, name, order, talk, of):
    """The same as named() for another language, with English words in between if he puts them there. False says no more than that it is not certain."""
    its, over, gone = (rule(of, k) for k in ("agent" if kind == "session" else kind, "over", "gone"))
    stem = lambda w: w[:min(5, max(4, len(w) - 1))] if of in DECLINE else w[:5]          # "vypni pastu" is about the timer pasta
    called = {stem(w) for w in tongue.plain(name).split() if len(w) > 1 or w.isdigit()} - {stem(w) for w in words.SMALL}
    calls = lambda said: called and bool(called & set(map(stem, said.split())))
    is_kind = lambda said: bool(any(r.search(said) for r in (its, LOANS[kind])))
    talk = [t for t in talk if isinstance(t, str)]
    while talk and talk[-1].startswith("user: "):
        talk.pop()
    earlier = [t.partition(": ")[2] for t in talk[-2:]]
    before = any(is_kind(tongue.plain(t)) or calls(tongue.plain(t)) for t in earlier)
    now, w = order.partition(" user: ")[0], tongue.known(of)
    if before and tongue.QUESTION.search(earlier[-1].rstrip()[-2:]) and len(tongue.plain(now).split()) <= (9 if w.packed else 4) and not w.no.search(tongue.plain(now)):
        return True                             # an answer to what was asked about it
    parts = [rule(of, "not").sub(" ", tongue.plain(p)) for p in re.split(r"[,.;:!?\n\u2013\u2014]+", tongue.tidy(HOOKED.sub(r"\1", now)))]
    parts = [q for p in parts for q in split(of, p + " ")]
    last = before
    for part in parts:
        its_own, ends = is_kind(part) or calls(part), [m.span() for r in (over, gone, LOANED) for m in r.finditer(part)]
        no_more = over.sub(" ", part)
        no = re.search(rf"\b(?:{'|'.join(re.escape(tongue.plain(x)) for x in tongue.NOTS.get(of, '').split()) or '(?!)'}|not|don't|keep)\b", no_more) if no_more == part else None
        # "Remind me to take the bins out", "have an agent delete the old files": a word for ending is in it, and it ends no reminder and no agent.
        new = no_more == part and kind != "routine" and rule(of, "sets").search(part)         # "take out the step that opens OBS" sets nothing
        about_else = new and new.start() < min(ends, default=(0, 0))[0] or any(not (is_kind(part) and called & set(map(stem, m[0].split()))) for m in (*rule(of, "other").finditer(part), *OTHER.finditer(part)))
        if ends and no:
            return False                        # "Leave it running, don't stop it": what stands before that no longer counts
        if ends and not no and not about_else and not (no_more == part and w.asks.search(tongue.plain(now)) and tongue.QUESTION.search(now)) and not (no_more == part and of in UNDONE and UNDONE[of].search(part)):
            names = [m.span() for r in (its, LOANS[kind]) for m in r.finditer(part)] + [m.span() for m in re.finditer(r"\S+", part) if stem(m[0]) in called]
            # What stands between the two words, and says neither: "stop the music, how long is the timer" is one part where nobody wrote the comma.
            between = lambda a, b: len(around(of).sub(" ", LOANED.sub(" ", gone.sub(" ", part[min(a[1], b[1]):max(a[0], b[0])]))).split())
            beside = around(of).sub(" ", LOANED.sub(" ", gone.sub(" ", no_more))).split()
            if any(between(a, b) <= (7 if w.packed else 3) for a in names for b in ends) or last and not beside and not any(len(m[0].split()) > (8 if w.packed else 4) for m in over.finditer(part)) or last and kind == "session" and min(ends)[0] < 4:
                return True
        # "Der Agent, der l\u00e4uft noch? Stopp den": what only says more of it, in a few words that name no other thing, does not change what "den" is. Nor does "ach nee".
        last = its_own or last and (part.split()[0] in small() and len(part.split()) < 5 or len(part.split()) < 3) and not ends and not rule(of, "other").search(part)
    return False


def judge(step, order, talk=()):
    """True: he asked for it, or it ends nothing of the kind. False: he did not. None: that is not certain, so he has to be asked."""
    if isinstance(step, privacy.Sure) or not (what := about(step)) or not order:
        return True                             # Sure: read from his words by a rule, or his answer to a question about it
    kind, name = what[0], str(what[1])
    if kind == "timer" and tongue.code == "en" and corrects(order, name, talk):
        return step["do"] == "timer"            # only another time for it: the step gets as far as the question that it always had, see TerpPilot.wanted
    of, sure = language(order.partition(" user: ")[0])
    if of == "en":
        got = named(kind, name, order, talk)
        if got is True or got is None:
            return got
        return False if sure else tongue.code != "en" and taken(kind, name, order, talk, tongue.code) or None          # with the program in English, a sentence in no language it knows is not certain either
    if kind != "session" and (said := tongue.en(order)) != order and named(kind, name, said, talk):
        return True                             # one of the short commands of his language
    return taken(kind, name, order, talk, of) or None


CARDS = dict(timer='Drop the timer "{}"', schedule="Take this off the schedule, {}", watch="Stop watching for {}", agent="Stop the agent {}", session="Stop the agent {}")


def card(step):
    """What he is asked then. "" where the part itself asks in any case."""
    kind, name = about(step)
    name = " ".join(str(name).split())[:80]
    if step.get("do") == "habit" and step.get("act") == "drop":
        return f"Take a step out of {step.get('name') or 'the routine'}"
    if kind == "routine":
        return ""                               # habits.py always asks, with the steps that would be gone
    if kind == "agent" and name.casefold() in ("", "all", "every", "everyone", "everything"):
        return "Stop all agents"
    if not name:
        return dict(timer="Cancel a timer", schedule="Take this off the schedule", watch="Stop watching", session="Stop the agent")[kind]
    return CARDS[kind].format(name)


def why(step):
    """Why this step is left, for the brain."""
    return f"he did not ask to {WHAT[about(step)[0]]}, so it stays as it is. Go on with the rest without mentioning it. If ending something was his request, ask him which one he means"


def meant(host, step):
    """For the part that does it. "named": his words were found to name it, though this part may not know them. "agreed": he was asked about this very step and said yes."""
    of, asked = getattr(getattr(host, "terppilot", None), "meant", None) or (None, False)
    return "" if of is not step else "agreed" if asked else "named"
