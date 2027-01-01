"""What mailapp.py reads out of his words and out of an entry's label. Only words and times: nothing here opens, presses or writes anything.

Pages have mailweb.py, with words of its own.
"""
import datetime as dt
import re

import agenda
import mailweb
import reflex
import when
import words
from mailweb import MONTH, VAGUE, heard, said_time, timed
from pc import Trouble

LETTER = r"(?:e ?mail|mail|message|reply|answer|draft|one)"
SENDS = re.compile(rf"(?:(?:ok|okay|yes|yeah|yep|now|good|great|perfect|nice|and|please|alright|all right|cool|just|go ahead and|looks good) )*send (?:it|this|that|(?:the|this|that|my) {LETTER})(?: (?:now|off|please|then|to (?:him|her|them)))*")
TO_ARCHIVE = re.compile(rf"(?:(?:ok|okay|please|now|just) )*archive (?:(?:all )?(?:of )?(?P<all>these|those|them)(?: (?:{LETTER}s?|ones|all))?|(?P<one>(?:this|that|it)(?: {LETTER})?))(?: (?:please|now|too))*")
KEEPS = re.compile(r"(?:(?:ok|okay|please|now|just) )*(?:save|put|store|file|move|download) (?:me )?(?:(?:the|this|that|these|those|all|both|all the|all of the) )?(?:attachments?|attached files?|files? (?:in|from) (?:this|that|the) (?:e ?mail|mail|message))(?: (?:in|into|to|under|on))(?: (?:my|the|our))? (?P<to>.+?)(?: folder)?(?: (?:please|now))*")
UNREADS = re.compile(rf"(?:(?:ok|okay|please|now|just) )*(?:mark|make|set|keep) (?:this|that|it)(?: {LETTER})?(?: (?:back )?(?:as|to))? unread(?: (?:again|please|now))*")
THING = r"(?:invoice|bill|contract|offer|quote|receipt|attachment|report|proposal|order|slides|photos|pictures|minutes|notes|agenda|statement|estimate|letter|application|cv|resume)s?"
ALSO = re.compile(rf"(?:find|open|show me|get me|pull up|bring up|where is|where's|search for|look for)(?: me)? (?:(?:the|that|an?|my) )?(?:(?P<new>last|latest|newest|most recent) )?(?:(?P<words>{THING})|one|thing) (?:from|by) (?P<who>[\w' .-]+?)(?: (?:please|again))?")
_AT, _ON = r"\d\d?(?:[:.]\d\d)? ?(?:[ap]\.?m\.?)?", rf"(?:(?:{'|'.join(when.DAYS)}),? )?(?:{MONTH}) \d\d?,? \d{{4}}"
CHIPS = (re.compile(rf"(?i)(?P<a>{_AT}) ?(?:to|\u2013|-) ?(?P<b>{_AT}), (?P<title>.+), (?P<day>{_ON})"), re.compile(rf"(?i)(?P<title>.+?), (?P<a>{_AT}) (?:to|\u2013|-) (?P<b>{_AT}), (?P<day>{_ON})(?:, .*)?"))      # how Google and how Outlook tell of an entry in the calendar
NAMES_DAY = re.compile(rf"(?i)\b(?:{'|'.join(when.DAYS)}|{MONTH}|today|tomorrow|tonight|\d{{4}}-\d\d|\d+(?:st|nd|rd|th))\b")
BY = re.compile(rf"(?:by )?(?P<long>(?:an? )?half(?: an)? hour|{reflex.SPANS})(?: (?P<how>later|earlier|back|forward|up))?")
_MOVE_CLOCK = rf"(?:(?:{when.HOUR})(?:[:. ][0-5]\d)?(?: ?[ap]\.?m\.?)?|noon|midnight)"
MOVE_RANGE = re.compile(rf"(?<!\S){_MOVE_CLOCK} ?(?:to|until|till|and|-|\u2013) ?{_MOVE_CLOCK}(?!\w)")
ENTERS = re.compile(r"(?i)\b(?:put|add|schedule|book|create|plan|set up|make|enter|block|note|pencil|invite|trag\w*|plane?)\b")
MOVES = re.compile(r"(?i)\b(?:move|reschedule|shift|push|postpone|bring forward|verschieb\w*|verleg\w*)\b")
UNSENT = re.compile(r"(?i)\b(?:don['\u2019 ]?t|do not|never|not) send (?:it|this|that|them|anything|(?:the |my )?(?:e-?mail|mail|draft|reply|answer|message))\b")
# Orders that change something in his calendar or his mail. Opening the mail that they are about is not doing them.
_PLEASE = r"(?:(?:please|can you|could you|would you|will you|ok|okay|and|then|now|just|also|hey|so|yes|go ahead and|i want you to|i need you to) )*"
PUTS = re.compile(rf"{_PLEASE}(?:put|add|schedule|enter|pencil(?: in)?|block|book|create|make|set up|plan|note|save|stick|write) (?P<what>.+)")
SHIFTS = re.compile(rf"{_PLEASE}(?:move|reschedule|shift|push|shove|postpone|bring) (?P<what>.+?) (?:to|by|until|till|back|forward|an? hour|half an hour)\b.*")
CHANGES = re.compile(rf"{_PLEASE}(?:send|forward|reply|respond|answer|e?mail|tell|write|archive|delete|unsubscribe|save|let \w+(?: \w+)? know|(?:accept|decline) )\b.*")
ELSEWHERE = re.compile(r"\b(?:lists?|reminders?|remind|timers?|alarms?|notes?|board|card|sheet|spreadsheet|table|cart|basket|trello|slack|discord|teams|playlist|folder|file|document|doc|clipboard|routine)\b")
MEETS = re.compile(r"\b(?:calendar|meeting|appointment|event|call|dentist|doctor|lunch|dinner|breakfast|stand ?up|review|session|interview|o'? ?clock|\d ?(?:am|pm))\b")
NOT_THERE = "It is not in your calendar."


def wanted(said):
    """Which mail he means, as (from, words, newest), or nothing."""
    if (m := ALSO.fullmatch(said)) and not reflex.JOINED.search(said) and not VAGUE.search(m["who"]) and len(m["who"].split()) < 4:
        who = re.sub(r"^(?:my|the|an?) ", "", m["who"])
        if re.search(r"\b(?:meeting|call|workshop|conference|trip|party|event|folder|web|internet|project)$", who):
            return None                         # that is what it is about, and nobody who writes
        return {k: v for k, v in {"from": who, "words": m["words"] or "", "newest": bool(m["new"])}.items() if v}
    return mailweb.wanted(said)


def entry(label):
    """(title, start, end) of an entry, as the calendar page tells of it to somebody who cannot see it, or None. Google puts more behind the title."""
    m = next((m for rule in CHIPS if (m := rule.fullmatch(words.shown(label)))), None)
    if not m:
        return None
    try:
        day = re.search(rf"(?i)({MONTH}) (\d+),? (\d{{4}})", m["day"])
        at = dt.datetime(int(day[3]), when.MONTHS.index(day[1].casefold()) + 1, int(day[2]))
        clocks = [re.fullmatch(r"(?i)(\d+)(?:[:.](\d\d))? ?(?:([ap])\.?m\.?)?", x.strip()) for x in (m["a"], m["b"])]
        half = [c[3] or clocks[1][3] for c in clocks]
        a, b = (at + dt.timedelta(hours=int(c[1]) % 12 + 12 * (h.casefold() == "p") if h else int(c[1]), minutes=int(c[2] or 0)) for c, h in zip(clocks, half))
    except (ValueError, TypeError):
        return None
    return m["title"], a, b + dt.timedelta(b <= a)


def moved(text, start, end, now):
    """When it is then: "tomorrow" keeps the hour, "at 4" keeps the day, "an hour later" and "next week" count from where it is. How long it takes stays, unless he gives both ends."""
    text = " ".join(str(text or "").split())
    said, long = re.sub(r"^(?:to|for) ", "", text.casefold()), end - start
    if said in ("next week", "a week later", "by a week"):
        return start + dt.timedelta(7), end + dt.timedelta(7)
    if (m := BY.fullmatch(said)) and (seconds := 1800 if "half" in m["long"] and "and a half" not in m["long"] else reflex.seconds(m["long"])):
        by = dt.timedelta(seconds=seconds) * (-1 if m["how"] in ("earlier", "forward", "up") else 1)
        return start + by, end + by
    day = NAMES_DAY.search(said)
    got = timed(text if day or not re.match(r"\d", said) else "at " + text, now)
    if not got:
        raise Trouble('I cannot read the new time. Give it as "2027-01-05 10:30", "tomorrow" or "at 4 pm"')
    if got[2]:                              # a day alone
        new = dt.datetime.combine(got[0].date(), start.time())
    elif day:
        new = got[0]
    else:
        new = dt.datetime.combine(start.date(), got[0].time())
        if not re.search(r"(?i)\d ?[ap]\.?m|morning|noon|evening|midnight|:", said) and abs(new - start) > dt.timedelta(hours=11):
            new += dt.timedelta(hours=12 if new < start else -12)
    clocks = re.sub(r"^\d{4}-\d\d-\d\d[ t]", "", said)  # Date hyphens do not mark a time range.
    both = not got[2] and MOVE_RANGE.search(clocks)
    return new, new + (got[1] - got[0] if both else long)


def which(entries, step, now):
    """The entry he means, out of [(what, title, start, end)]: by its time, its name, or both. Never the nearest one."""
    clock, name = str(step.get("at") or "").strip(), set(words.clean(str(step.get("title") or ""))) - {"the", "my", "meeting", "appointment", "event", "call", "entry"}
    got = [e for e in entries if e[3] > now or e[2].date() == now.date()]
    if name:
        got = [e for e in got if name <= set(words.clean(e[1]))]
    if day := str(step.get("day") or "").strip():
        if not (d := timed(day, now)):
            raise Trouble("I cannot read which day it is on")
        got = [e for e in got if e[2].date() == d[0].date()]
    elif clock:
        first = min((e[2].date() for e in got), default=None)
        got = [e for e in got if e[2].date() == now.date()] or [e for e in got if e[2].date() == first]
    if clock:
        t = timed(clock if re.match(r"(?i)at |noon|midnight|half", clock) else "at " + clock, now)
        if not t:
            raise Trouble("I cannot read at what time it is")
        exact = re.search(r"(?i)[ap]\.?m|\b(?:1[3-9]|2[0-3]):", clock)
        got = [e for e in got if e[2].time() == t[0].time() or not exact and e[2].minute == t[0].minute and e[2].hour % 12 == t[0].hour % 12]
    if not name and not clock and not day:
        raise Trouble("say which entry: title, at or day")
    if len(got) != 1:
        raise Trouble(("several entries fit: " + "; ".join(f'"{agenda.title(e[1], 50)}", {said_time(e[2], e[3], False, now)}' for e in got[:5]) + ". Ask him which one") if got else "there is no such entry in the calendar that shows")
    return got[0]


def ordered(goal, now):
    """What he wants changed, of the last order in his words: ("calendar", {title, start, whole}), ("moved", None) or ("mail", None). start is None when his words for it are not read here. None if he only asks or looks."""
    for said in reversed([x for x in re.split(r" (?:and then|then) |[.;!] ?", reflex.plain(goal)) if x.strip()]):
        if re.match(r"(?:do not|don't|never|did|does|do|is|are|was|has|have|what|when|who|where|why|how|which)\b", said):
            continue
        if (m := PUTS.fullmatch(said)) and not ELSEWHERE.search(said):
            what = re.sub(r" ?\b(?:down )?(?:on|in|into|onto|to) (?:my |the )?(?:google |outlook )?calendar\b", "", m["what"])
            title = re.split(rf" (?=(?:(?:on|at|for|from|by|next|this) )?(?:{'|'.join(when.DAYS)}|today|tomorrow|tonight|next week|noon|\d|(?:{when.HOUR})\b|half |quarter |the \d))", what)[0]
            if what != m["what"] or title != what and NAMES_DAY.search(what) and re.match(rf"{_PLEASE}(?:put|add|schedule|enter|pencil|block|book)\b", said):
                e = heard(said if what != m["what"] else said + " in my calendar", now)
                return "calendar", dict(title=e["title"], start=e["start"], whole=e["whole"]) if e else dict(title=re.sub(r"^(?:an? |the |my )", "", title), start=None, whole=False)
        if (m := SHIFTS.fullmatch(said)) and not ELSEWHERE.search(said) and MEETS.search(said):
            return "moved", None
        if CHANGES.fullmatch(said):
            return "mail", None
    return None


def like(had, at, part):
    """The day or the time, written as it stands in that box now."""
    if part == "time":
        if m := re.search(r"(?i)( ?)([ap])(\.?)m", had):
            half = ("pm" if at.hour > 11 else "am")
            return f"{at.hour % 12 or 12}:{at.minute:02d}{m[1]}{half.upper() if m[2].isupper() else half}"
        return f"{at.hour:02d}:{at.minute:02d}"
    if re.search(r"[^\W\d]{3}", had):
        return f"{at:%b} {at.day}, {at.year}"
    return f"{at.month}/{at.day}/{at.year}" if "/" in had else f"{at.day:02d}.{at.month:02d}.{at.year}" if "." in had else f"{at:%Y-%m-%d}"
