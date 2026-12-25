"""Clock times in his own words, without a model: "wake me at six thirty", "remind me every weekday at nine to ...", "remind me on March 3 at noon to ...".

    asked(said, now)     what he said, as the step the planner would write for it. Nothing unless every word of it is understood
    row(step, now)       that step as a line for pc.Timers: its next moment, and how it comes back
    catch_up(row, now)   the last moment of a line that is due, and the next one
    told(row)            that line in words, for "Okay, ..."
    answer(text)         what he says to something that rings: 0 for "okay", seconds for "snooze"
    change(said)         "five more minutes on the pasta", "pause the timer": what is to happen to one that runs, and to which

All of it goes by the clock on the wall: every day at nine stays nine when the clocks change.
"""
import datetime as dt
import re
import time

import reflex
import tongue
import words

DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
MONTHS = "january february march april may june july august september october november december".split()
SPANS = dict(daily=[0, 1, 2, 3, 4, 5, 6], weekdays=[0, 1, 2, 3, 4], weekends=[5, 6])
KEYS = ("kind", "days", "clock", "every", "rang", "left")       # what a line may have besides its moment and what it is about. left: it is paused, with so many seconds to go
FAR = 5 * 366 * 86400

# ---- reading ---------------------------------------------------------------
UNITS = {w: n for n, w in enumerate("first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split(), 1)}
UNITS |= {f"{ten} {w}": n + UNITS[w] for ten, n in (("twenty", 20), ("thirty", 30)) for w in list(UNITS)[:9] if n + UNITS[w] < 32} | {"thirtieth": 30}
HOURS = {w: n for w, n in reflex.NUMBERS.items() if 1 <= n <= 12}
any_of = lambda names: "|".join(sorted(names, key=len, reverse=True))
SIXTY = rf"(?:{any_of(reflex.TENS)})(?: (?:{any_of(list(reflex.NUMBERS)[1:10])}))?|{any_of(list(reflex.NUMBERS)[1:])}"
HOUR = rf"\d\d?|{any_of(HOURS)}"
PART = r"am|pm|in the (?:morning|afternoon|evening)|at night|tonight|this (?:morning|afternoon|evening)"
TIME = re.compile(rf"(?:(?P<at>at|around|for) )?(?:(?P<noon>noon|midday|midnight)|(?P<h2>{HOUR}) (?P<m>[0-5]\d|(?:oh|o) (?:{any_of(list(reflex.NUMBERS)[1:10])})|{SIXTY})(?= |$)|(?P<both>\d{{3,4}})"
                  rf"|(?:(?P<off>half|a quarter|quarter|\d\d?|{SIXTY})(?: minutes?)? (?P<way>past|after|to|till|before|of) )?(?P<h>{HOUR}))(?P<oc> o ?'?clock)?(?: (?P<part>{PART}))?(?= |$)")
DATE = rf"(?P<d>\d\d?(?:st|nd|rd|th)?|{any_of(UNITS)})"
OF_DAY = r"(?: (?P<of>morning|afternoon|evening|night))?"
DAY = re.compile("(?:" + "|".join((r"(?P<near>the day after tomorrow|today|tonight|tomorrow|this(?= (?:morning|afternoon|evening)))" + OF_DAY, rf"(?:on )?(?:this )?(?P<week>{'|'.join(DAYS)})" + OF_DAY.replace("<of>", "<of2>"),
                 rf"(?:on )?(?:the )?(?:(?P<mon>{'|'.join(MONTHS)}) (?:the )?{DATE}|{DATE.replace('<d>', '<d2>')} (?:of )?(?P<mon2>{'|'.join(MONTHS)}))(?: (?P<year>20\d\d))?",
                 rf"on the {DATE.replace('<d>', '<d3>')}", r"in (?P<n>a|\d+|\w+) (?P<unit>days?|weeks?)")) + ")(?= |$)")
LIST = rf"(?P<list>(?:{'|'.join(DAYS)})s?(?:(?: and| on)*(?: every| each)? (?:{'|'.join(DAYS)})s?)*)"
EVERY = re.compile(rf"(?:(?P<all>every ?day|each day|daily|every single day)|(?:every|each) (?P<of>morning|afternoon|evening|night)|(?P<work>(?:every |each |on |all )?weekdays?|(?:every|each) work ?day)|(?P<end>(?:every |on )?weekends?)|"
                   rf"(?:every|each) {LIST}|on (?P<plural>(?:{'|'.join(DAYS)})s(?: and (?:on )?(?:{'|'.join(DAYS)})s)*)){OF_DAY.replace('<of>', '<of2>')}(?= |$)")
OFTEN = re.compile(r"every (?:(?P<half>half (?:an )?hour)|(?:(?P<n>[a-z]+(?: [a-z]+)?|\d+) )?(?P<unit>minutes?|hours?))(?= |$)")
GO = r"(?:(?:set|make|create|add|give me|start|put on) )?(?:up )?(?:(?:me )?(?:an?|another|the|my) )?"
CALLED = r"(?:to|about|that|for|called|named|labeled)"
ALARMS = [re.compile(x) for x in (r"(?:wake|get) me(?: up)? (?P<rest>.+)", rf"{GO}(?:(?P<b>[a-z]+) )?alarm(?: clock)? (?P<rest>.+)", rf"{GO}(?P<when>.+?) alarm(?: clock)?(?: (?P<a>{CALLED} .+))?",
                                  r"(?P<when>.+) (?:wake|get) me(?: up)?(?: (?P<a>(?:to|for) .+))?")]
REMINDERS = [re.compile(x) for x in (r"remind me (?P<rest>.+)", rf"{GO}reminder(?: for me)? (?P<rest>.+)", r"(?P<when>.+?) remind me (?P<a>(?:to|about|that) .+)")]
SPAN = re.compile(rf"(?:in|for) (?P<span>{reflex.SPANS})(?: from now)?")
VAGUE = re.compile(r"\b(?:this|these|those|every|each|next|weekly|monthly|yearly)\b|\b(?:to|about) (?:that|it)\b")       # the brain sees what he means and can write it down
OPEN = re.compile(r" (?:in the (?:morning|afternoon|evening)|this (?:morning|afternoon|evening)|at night)$")
SPEAKS = re.compile(r"\b(?:wake|get me up|alarm|remind|reminder)\b")


def read(text, tail=""):
    """The day and the time in these words, if they are nothing else. tail: at the end of what it is about, where a bare number is no time, and "for four" is only one for an alarm."""
    got = {}
    while text:
        for name, rule in (("often", OFTEN), ("every", EVERY), ("day", DAY), ("time", TIME)):
            m = None if name in got else rule.match(text)
            if m and not (name == "time" and tail and not (m["at"] and (m["at"] != "for" or tail == "alarm") or m["noon"] or m["part"] or m["oc"])):
                got[name], text = m, text[m.end():].lstrip()
                break
        else:
            return None
    return got if got and len({"often", "every", "day"} & set(got)) < 2 and not ("often" in got and "time" in got) else None


def of_time(m):
    """Hour, minute, which half of the day he said, and whether the hour can only be one."""
    if m["noon"]:
        return (0, 0, "midnight", True) if m["noon"] == "midnight" else (12, 0, "", True)
    n = lambda x: reflex.number(re.sub(r"^oh? ", "", x))
    raw = m["h"] or m["h2"] or m["both"][:-2]
    h, minute, exact = n(raw), n(m["m"] or (m["both"] or "")[-2:] or "0"), bool(m["m"]) and raw[0] == "0"
    if m["off"]:
        off = 30 if m["off"] == "half" else 15 if "quarter" in m["off"] else n(m["off"])
        if not off or off > 59 or h > 12 or m["off"] == "half" and m["way"] != "past":
            return None
        h, minute = (h, off) if m["way"] in ("past", "after") else (h - 1 if h > 1 else 12, 60 - off)
    return None if h > 23 or minute > 59 or m["oc"] and h > 12 else (h, minute, m["part"] or "", exact or h > 12 or h == 0)


def usual(h, alarm):
    """Nobody said which half of the day: what people mean by it on some other day."""
    return h if h == 12 or (4 if alarm else 7) <= h < 12 else h + 12


def on_day(m, now):
    """The day he named: a date, or None if there is none such."""
    today = now.date()
    if m["near"]:
        return today + dt.timedelta({"tomorrow": 1, "the day after tomorrow": 2}.get(m["near"], 0))
    if m["week"]:
        return today + dt.timedelta((DAYS.index(m["week"]) - today.weekday()) % 7)
    if m["n"]:
        n = 1 if m["n"] == "a" else reflex.number(m["n"])
        return today + dt.timedelta(n * (7 if "week" in m["unit"] else 1)) if n else None
    raw, month = m["d"] or m["d2"] or m["d3"], m["mon"] or m["mon2"]
    d = UNITS.get(raw) or int(re.sub(r"\D", "", raw))
    for k in range(48):                         # the next one there is: the 31st, or February 29
        y, mo = (today.year + k, MONTHS.index(month) + 1) if month else (today.year + (today.month - 1 + k) // 12, (today.month - 1 + k) % 12 + 1)
        try:
            day = dt.date(int(m["year"] or y), mo, d)
        except ValueError:
            continue
        if day >= today:
            return day
    return None


def meant(got, alarm, wake, now):
    """The step for what was read, or None when only somebody who thinks can tell."""
    if m := got.get("often"):
        n = 30 if m["half"] else (reflex.number(m["n"]) or 0 if m["n"] else 1) * (60 if m["unit"].startswith("h") else 1)
        return dict(every=n) if n and not alarm else None
    day, every, today, morning = got.get("day"), got.get("every"), now.date(), ("am", "morning")
    of = next((x for m in (day, every) if m for x in (m["of"], m["of2"]) if x), "") or ("night" if day and day["near"] == "tonight" else "")
    t = of_time(got["time"]) if "time" in got else None if of or alarm or not day or day["near"] else (now.hour, now.minute, "", True) if day["n"] else (9, 0, "", True)
    if not t:                                   # "tomorrow", "every day": when exactly? A date alone is in the morning, "in three days" is at this time of day
        return None
    h, m, part, sure = t
    if part and of and part != "midnight" and part.endswith(morning) != (of == "morning") and not (of == "night" and part == "am" and h % 12 < 5):
        return None                             # "tomorrow morning at 7 pm"
    half, night = part or of, "night" in part or of == "night"
    if half and not sure:
        h, sure = h % 12 + 12 * (not half.endswith(morning) and not (night or "evening" in half and h == 12) or night and part not in morning and 5 <= h < 12), True
    elif half and part != "midnight" and (h < 12) != half.endswith(morning) and not (night and h < 5):
        return None                             # "15:00 in the morning"
    full = tongue.code != "en"                  # his clock counts to 24: the evening is "18 Uhr 45" there and midnight "0 Uhr", so for an alarm 6:45 is the morning and 12 is noon
    if alarm and full and not sure and 0 < h < 4 and (every or day and day["near"] != "today"):
        return None                             # "morgen um 3": before the early flight, or in the afternoon?
    late = night and h < 5                      # the night goes on after midnight
    at = lambda hour: dict(at=f"{hour:02}:{m:02}")
    stamp = lambda d, hour: dt.datetime.combine(d, dt.time(hour, m))
    if every:
        some = every["list"] or every["plural"]
        days = SPANS["weekdays"] if every["work"] else SPANS["weekends"] if every["end"] else sorted({DAYS.index(x) for x in re.findall("|".join(DAYS), some)}) if some else SPANS["daily"]
        if part == "midnight" and len(days) < 7:
            return None                         # Friday at midnight: the night before or the one after?
        return dict(at(h if sure else usual(h, alarm)), days=sorted((d + late) % 7 for d in days))
    if day or part.startswith(("this", "tonight")):
        date = on_day(day, now) if day else today
        if not date or part == "midnight" and date != today:
            return None
        if late and not (date == today and stamp(date, h) > now):
            date += dt.timedelta(1)
        hours = [h] if sure else [h % 12, h % 12 + 12] if date == today else [usual(h, alarm)]
        hit = next((x for x in hours if stamp(date, x) > now), None)
        if hit is None and day and day["week"]:         # it is Friday, and he means the next one
            date, hit = date + dt.timedelta(7), h if sure else usual(h, alarm)
        return dict(at(hit), on=date.isoformat()) if hit is not None else None
    soon, other = sorted(min(x for k in (0, 1) if (x := stamp(today + dt.timedelta(k), hour)) > now) for hour in ([h, h] if sure else [h % 12, h % 12 + 12]))
    hours = (soon - now).total_seconds() / 3600
    if not sure and ((not 1 <= soon.hour < 17 if full else 17 <= soon.hour < 23) and not (now.hour < 18 and hours <= (2 if wake or full else 8)) if alarm else soon.hour < 6 and hours > 4):
        soon = other                            # "wake me at seven", said in the evening, is the morning; "remind me at five to call mom" is not the middle of the night
    return dict(at(soon.hour), on=soon.date().isoformat())


def named(text):
    """What it is for, without the word in front: only "to call mom" keeps it, because it rings with "Time to call mom"."""
    m = re.fullmatch(rf"({CALLED}) (.+)", text or "")
    return ("to " if m[1] == "to" else "") + m[2] if m else ""


def split(text, alarm):
    """When, and what for, in either order, or the day in front and the time behind."""
    if got := read(text):
        return got, ""
    for x in reversed(list(re.finditer(rf" (?={CALLED} )", text))):        # "at a quarter to seven to call mom"
        if got := read(text[:x.start()]):
            what, more = tail(text[x.end():], alarm)
            if more and "time" in got and ("day" in more or "every" in more) and "time" not in more and not {"day", "every"} & set(got):
                return None, ""                 # "at five to get ready for the meeting on Friday": is Friday the reminder's or the meeting's?
            return (got | more, named(what)) if more and "often" not in got and set(more) == {"time"} and "time" not in got else (got, named(text[x.end():]))
    what, got = tail(text, alarm) if re.match(CALLED + " ", text) else ("", None)
    return got, named(what)


def tail(text, alarm):
    """What it is about, and the time at the end of it. "A ticket for Friday" has none."""
    for x in re.finditer(r"(?<! for)(?<! by)(?<! on)(?<! of)(?<! at)(?<! to)(?<! the)(?<! before)(?<! after)(?<! until)(?<! from)(?<! since)(?<! next)(?<! last)(?<! about)(?<! with)(?<! and) ", text):
        if got := read(text[x.end():], "alarm" if alarm else "reminder"):
            return text[:x.start()], got
    return text, None


def asked(said, now=None):
    """said: reflex.plain() of his words. Two things at once, or anything that is not clear, is for the brain."""
    if not SPEAKS.search(said) or len(said) > 200:
        return None
    said, now = re.sub(r"\b([ap]) m\b", r"\1m", re.sub(r"(?<=\d)(am|pm)\b", r" \1", said)), dt.datetime.fromtimestamp(time.time() if now is None else now)
    for alarm, rule in [(True, x) for x in ALARMS] + [(False, x) for x in REMINDERS]:
        if not (m := rule.fullmatch(said)):
            continue
        d = m.groupdict()
        if alarm and "rest" in d and (span := SPAN.fullmatch(d["rest"])) and (seconds := reflex.seconds(span["span"])):
            return dict(seconds=round(seconds), alarm=True) if 60 <= seconds <= 86400 else None        # "wake me in twenty minutes"
        got, name = split(d["rest"], alarm) if "rest" in d else (read(d["when"]), named(d["a"]))
        first = d.get("b") or ""
        if first in ("daily", "weekday", "weekend") and got:
            got = read("every " + first.replace("daily", "day") + " " + got["time"][0]) if set(got) == {"time"} else None
        elif first and first != "new":
            name = name or first
        if got and "time" in got and not (got["time"]["part"] or got["time"]["noon"]) and OPEN.search(name):
            return None                         # "at nine to call Ana in the evening": is that nine in the evening, or what the call is?
        if got and (name or alarm) and not (reflex.JOINED.search(name) or VAGUE.search(name) or SPEAKS.search(name) or first in ("recurring", "repeating")):
            step = meant(got, alarm, "wake me" in said or "get me up" in said, now)
            return step and dict(step, **({"alarm": True} if alarm else {}), **({"for": name} if name else {}))
    return None


# ---- the line for the list -------------------------------------------------
def row(step, now):
    """What he or the planner wants, as {at, what, kind, and days with clock, or every}. Raises ValueError with words for him."""
    what = str(step.get("for") or "").strip()[:120].encode("utf-8", "ignore").decode()
    alarm = step.get("alarm") is True
    out = dict(at=0.0, what=what or ("Alarm" if alarm else "Reminder"), kind="alarm" if alarm else "reminder")
    if step.get("every"):
        if not 1 <= float(step["every"]) <= 60 * 24 * 60:
            raise ValueError("that is not a time I can set")
        return dict(out, at=now + 60 * float(step["every"]), every=float(step["every"]))
    m = re.fullmatch(r"(\d\d?):(\d\d)(?::00)?(?: ?([ap])\.?m\.?)?", str(step.get("at") or "").strip().casefold())
    h = int(m[1]) if m else 99
    if m and m[3] and 1 <= h <= 12:
        h = h % 12 + 12 * (m[3] == "p")
    if h > 23 or int(m[2]) > 59:
        raise ValueError("it needs a time, such as 18:30")
    clock = f"{h:02}:{m[2]}"
    if days := step.get("days"):
        some = [x[:3] for x in re.findall(r"[a-z]+", " ".join(map(str, days)).casefold())] if isinstance(days, list) else [str(days).casefold()[:3]]
        days = SPANS.get(days) if isinstance(days, str) and days in SPANS else sorted({x for x in days if x in range(7)} if isinstance(days, list) and all(type(x) is int for x in days) else {n for n, d in enumerate(DAYS) if d[:3] in some})
        if not days:
            raise ValueError("it needs days, such as daily, weekdays or mon")
        out.update(days=list(days), clock=clock)
        return dict(out, at=following(out, now))
    try:
        date = dt.date.fromisoformat(str(step["on"])) if step.get("on") else None
    except ValueError:
        raise ValueError("that is not a date")
    out["at"] = at(date, clock) if date else following(dict(clock=clock, days=SPANS["daily"]), now)
    if out["at"] <= now:
        raise ValueError("that time is already over")
    if out["at"] > now + FAR:
        raise ValueError("that is too far away")
    return out


def at(date, clock):
    return dt.datetime.combine(date, dt.time(*map(int, clock.split(":")))).timestamp()


def following(t, after):
    """The next time a line that comes back is due, after this moment. The thousandths stay as they are: two at the same minute differ in them, see pc.Timers.put."""
    if t.get("every"):
        step = 60 * t["every"]
        return t["at"] + step * (int(max(0, after - t["at"]) // step) + 1)
    day = dt.datetime.fromtimestamp(after).date()
    return next(x for n in range(9) if (day + dt.timedelta(n)).weekday() in t["days"] and (x := at(day + dt.timedelta(n), t["clock"]) + t.get("at", 0) % 1) > after)


def catch_up(t, now):
    """A line that is due. When it last was, however long the PC was off, and when it is again, or None."""
    last = t["at"]
    if not (t.get("days") or t.get("every")):
        return last, None
    if t.get("every"):
        last += 60 * t["every"] * int((now - last) // (60 * t["every"]))
    else:
        days = (dt.datetime.fromtimestamp(now).date() - dt.timedelta(n) for n in range(8))
        last = next((x for d in days if d.weekday() in t["days"] and last <= (x := at(d, t["clock"]) + last % 1) <= now), last)
    return last, following(t, now)


def ahead(t, most=14):
    """Its next moments, for Windows' own list: a line that comes back rings on while this program is closed."""
    out = [t["at"]]
    while len(out) < most and (t.get("days") or t.get("every")):
        out.append(following(t, out[-1]))
    return out


def sound(t):
    """A line from the file, if it makes sense. Raises whatever it likes otherwise."""
    out = dict(at=float(t["at"]), what=str(t["what"]), **{k: t[k] for k in KEYS if t.get(k)})
    if out.get("days") or out.get("every"):
        following(out, time.time())
    if out.get("every", 1) < 1:
        raise ValueError("again and again without a pause")
    if "rang" in out:
        out["rang"] = float(out["rang"])
    if "left" in out:
        out["left"] = float(out["left"])
        if not 0 < out["left"] <= FAR:
            raise ValueError("no time that can be left")
    return out


# ---- in words ---------------------------------------------------------------
def often(t):
    """"every weekday", "every Monday and Thursday", "every 30 minutes"; nothing for a line that rings once."""
    if t.get("every"):
        n, unit = (t["every"] / 60, "hour") if t["every"] % 60 == 0 else (t["every"], "minute")
        return f"every {unit}" if n == 1 else f"every {n:g} {unit}s"
    if not t.get("days"):
        return ""
    span, names = next((n for n in SPANS if SPANS[n] == t["days"]), ""), [DAYS[d].capitalize() for d in t["days"]]
    return dict(daily="every day", weekdays="every weekday", weekends="every Saturday and Sunday").get(span) or "every " + " and ".join(filter(None, (", ".join(names[:-1]), names[-1])))


def at_times(t):
    """"every weekday at 9:00 AM", for one that comes back, and "at 9:00 AM" for one that does not."""
    if t.get("left"):
        return "paused"
    return (often(t) + ("" if t.get("every") else " at " + clock(t["at"], False))).strip()


def clock(at, day=True, now=None):
    """"6:10 PM", with the day if that is not today."""
    t, today = dt.datetime.fromtimestamp(at), dt.datetime.fromtimestamp(time.time() if now is None else now).date()
    days = (t.date() - today).days * day
    return (t.strftime("%I:%M %p").lstrip("0") if tongue.code == "en" else f"{t.hour}:{t.minute:02}") + ("" if days == 0 else " tomorrow" if days == 1 else t.strftime(" on %A" if -7 < days < 7 else f" on %B {t.day}" + ("" if t.year == today.year else ", %Y")))


def told(t, now=None):
    """What is set, for "Okay, ...": when he hears the time he notices a wrong one."""
    what = "" if t["what"] in ("Alarm", "Reminder") else t["what"]
    at = at_times(t) if often(t) else "at " + clock(t["at"], True, now)
    return (f"the alarm rings {at}" if t.get("kind") == "alarm" else f"I'll remind you {at}") + (f" {yours(what)}" if what.startswith("to ") else what and f": {yours(what)}")


def brief(step):
    """A step of the planner, for the bar while it works: "Set a timer for 20 minutes", "Set an alarm for 06:30"."""
    if step.get("cancel"):
        return f"Cancelled {step['cancel']}"
    kind = "an alarm" if step.get("alarm") is True else "a reminder" if step.get("at") or step.get("every") or str(step.get("for")).startswith("to ") else "a timer"
    return f"Set {kind} " + (f"every {step['every']} minutes" if step.get("every") else f"for {step.get('at') or reflex.lasting(round(60 * float(step.get('minutes') or 0) + float(step.get('seconds') or 0)))}")


def called(t, name):
    """Does he mean this one by "7 am", "laundry", "daily"? A number is its time, to the minute."""
    said = [str(reflex.number(x) or x) for x in re.sub(r"\b([ap]) m\b", r"\1m", name).split() if x not in ("the", "my", "o'clock", "clock", "o", "at", "for", "00")]
    hour, minute, half = dt.datetime.fromtimestamp(t["at"]).strftime("%I %M %p").lstrip("0").casefold().split()         # not clock(): that has no AM and PM in other languages
    numbers = [x.lstrip("0") for x in said if x.isdigit()]
    has = set(words.clean(t["what"])) | {half, str(t.get("kind")), "daily" if t.get("days") == SPANS["daily"] else ""} | set(words.clean(often(t)))
    return bool(said) and numbers in ([], [hour] + [minute.lstrip("0")] * (minute != "00")) and {x for x in said if not x.isdigit()} <= has


def yours(what):
    """His words, said back to him: "to call my mom" is "to call your mom"."""
    turn = {"my": "your", "i": "you", "i'm": "you're", "i've": "you've", "i'll": "you'll", "me": "you", "mine": "yours", "myself": "yourself", "am": "are"}
    return re.sub(r"(?i)\b(?:i'm|i've|i'll|myself|mine|my|me|i(?! am\b)|i am)\b", lambda m: "you are" if m[0].casefold() == "i am" else turn[m[0].casefold()], what)


# ---- a timer that runs already --------------------------------------------------
MORE = re.compile(r"\b(more|extra|additional) (hours?|minutes?|mins?|seconds?|secs?)\b")
ANOTHER = re.compile(rf"\b(?:another|an (?:extra|additional)) (?:(?=(?:hour|minute|min|second|sec)\b)|({reflex.SPAN}))")
S, WHO = reflex.SPANS.replace("(", "(?P<span>", 1), r"(?P<who>[\w']+(?: [\w']+){0,6})"
LONGER = [re.compile(x) for x in (rf"add {S}(?: more)?(?: (?:on|to|onto|for) {WHO})?", rf"(?:(?:put|set|give me|i need|just) )?{S} more (?:on|to|onto|for|with) {WHO}", rf"put {S} (?:on|onto) {WHO}", rf"give {WHO} {S} more",
                                  rf"(?:extend|lengthen) {WHO} by {S}", rf"make {WHO} {S} longer")]
SHORTER = [re.compile(x) for x in (rf"(?:take|knock|shave|cut) {S} (?:off|from|off of|away from)(?: {WHO})?", rf"(?:take|knock|shave|cut) off {S}", rf"(?:subtract|remove|deduct) {S} from {WHO}", rf"shorten {WHO} by {S}", rf"make {WHO} {S} shorter")]
HOLD = [re.compile(x) for x in (rf"(?:pause|hold|freeze|halt|suspend) {WHO}", rf"(?:put|set) {WHO} on (?:pause|hold)")]
GO_ON = [re.compile(x) for x in (rf"(?:resume|unpause|unfreeze|continue|(?:carry|go|keep) on with|keep going with) {WHO}", rf"let {WHO} (?:run|go) on", rf"start {WHO} again")]
ONE = re.compile(r"(?:(?:the|my|that|this) )?(?:(?P<a>(?!(?:the|my|an?)\b)[\w']+(?: [\w']+){0,5}?) )?timer(?P<s>s)?(?: (?:for|called|about) (?:(?:the|my) )?(?P<b>.+))?")
ALL = re.compile(r"(?:all|both)(?: of)?(?: (?:the|my))?|every")


def change(said):
    """said: his words, clean. Gives {act: more, less, pause or on; seconds; name; every}, or nothing. Pausing needs the word timer: "pause" and "pause the video" are for what plays.
    more and less without it are for one that has just this name, and it is the caller who knows whether there is any."""
    said = MORE.sub(r"\2 more", ANOTHER.sub(lambda m: f"{m[1]} more " if m[1] else "one more ", said))
    said = " ".join(MORE.sub(r"\2 more", said).split())
    for act, rules in (("more", LONGER), ("less", SHORTER), ("pause", HOLD), ("on", GO_ON)):
        for m in filter(None, (rule.fullmatch(said) for rule in rules)):
            d = m.groupdict()
            seconds, who = reflex.seconds(d["span"]) if "span" in d else 0, d.get("who") or ""
            if seconds is None or "span" in d and not 1 <= seconds <= 86400:
                return None
            t = ONE.fullmatch(who)
            every = bool(t and (t["s"] or t["a"] == "every"))
            name = "" if t and ALL.fullmatch(t["a"] or "") else (t["a"] or t["b"] or "") if t else re.sub(r"^(?:the|my|that) ", "", who)
            if t and t["a"] and t["b"] and name or not t and (act in ("pause", "on") or bool(who) and set(name.split()) <= words.SMALL | {"it", "this", "that", "me", "one"}) or reflex.JOINED.search(name):
                return None
            return dict(act=act, name=name, **({"seconds": round(seconds)} if seconds else {}), **({"every": True} if every else {}))
    return None


def which(rows, name, still=None):
    """The timers he can mean by this name, all of them without one. Not the alarms and reminders at a time on the clock: those have no time that runs.
    still: he wants one that stands, or one that runs, and gets another only if there is none like that."""
    rows = [t for t in rows if not t.get("kind") and not often(t)]

    def fit(name):
        said = words.clean(name)
        hit = [t for t in rows if set(said) <= set(words.clean(t["what"]))] if said else [t for t in rows if not t["what"].startswith("to ")] or rows
        hit = said and [t for t in hit if words.clean(t["what"]) == said] or hit         # "pasta", beside "pasta sauce"
        return [t for t in hit if still is None or ("left" in t) == still] or hit
    order, _, rest = name.partition(" ")
    if (hit := fit(name)) or order not in ("first", "next", "last"):
        return hit
    hit = sorted(fit(rest), key=lambda t: t.get("left") or t["at"] - time.time())       # "the first timer", "the first pasta timer"
    return hit[-1:] if order == "last" else hit[:1]


# ---- his answer ---------------------------------------------------------------
LEAD = re.compile(r"^(?:(?:ok|okay|alright|all right|hey|terp ?pilot|terp|please|yeah|yep|yes|no|oh|just|and|thanks|thank you|can you|could you|sure|ugh|god|i'm up|i'm awake) )+")
HEARD = re.compile(r"(?:ok|okay|okey|alright|all right|yes|yeah|yep|yup|sure|fine|cool|thanks|thank you|got it|gotcha|done|on it|will do|i will|i know|i did(?: it| that)?|i(?:'m| am) (?:up|awake|on it|coming|doing it)|i (?:hear|heard) (?:you|it|that)|already did(?: it)?)(?: (?:now|already|thanks|thank you|terp))*")
WHAT = r"(?: (?:it|that|this|(?:(?:the|my|this|that) )?(?:alarm|timer|reminder|ringing|ring|sound|noise|bell|beeping)))"
OFF = re.compile(rf"(?:stop|hush|cancel|dismiss|silence|end|quiet|enough|shut up|be quiet|shush|turn(?: off)?{WHAT}? ?off|turn off{WHAT}|(?:stop|cancel|dismiss|silence|end|kill|mute|quit){WHAT}|stop ringing|shut{WHAT} (?:up|off))(?: (?:now|please|already|thanks|thank you))*")
LATER = re.compile(rf"(?:snooze(?:{WHAT})?|(?:remind|wake|tell|ring) me (?:again )?later|later|not now|not yet|again later|a (?:bit|little) (?:more|longer|later))")
IN = re.compile(rf"(?:snooze(?:{WHAT})?|(?:remind|wake|tell|ring|ask) me(?: up)?|give me|i need|again|just)?(?: ?(?:again|for|in|by|another))*(?:^| |(?<= ))(?P<span>{reflex.SPANS})(?: (?:more|longer|again|later|from now))?")
NAMED = re.compile(r"(?i)\b(?:snooze|alarm|timer|reminder|ringing|beeping)\b")
SNOOZE = 600


def unnamed(text, ringing):
    """"Five more minutes on the pasta", while the pasta and nothing else rings, is "five more minutes". So is "add five minutes to the timer" while a timer rings, whatever else still runs."""
    if not ringing or not (c := change(" ".join(words.clean(text)))) or c["act"] != "more" or c.get("every"):
        return text
    if c["name"]:
        his = len(ringing) == 1 and set(c["name"].split()) <= set(words.clean(ringing[0]["what"]))
    else:
        his = any(not t.get("kind") for t in ringing)
    return f"{c['seconds']} seconds" if his else text


def answer(text, plain=True):
    """Seconds until it is to ring again, 0 if he has heard it, None if he says something else. plain: "okay" and "yes" count, because nothing else was asked."""
    said = " ".join(words.clean(tongue.en(text)))
    bare = re.sub(r"(?: (?:please|thanks|thank you|now|terp ?pilot|terp|okay|ok))+$", "", LEAD.sub("", said + " ").strip()) or said
    if plain and (HEARD.fullmatch(said) or HEARD.fullmatch(bare) or words.verdict(text)):
        return 0
    if OFF.fullmatch(bare) or words.is_stop(text):
        return 0
    if (m := re.fullmatch(r"snooze (?:until|till) (.+)", bare)) and (got := read(re.sub(r"\b([ap]) m\b", r"\1m", m[1]))) and "time" in got and (step := meant(got, True, True, dt.datetime.now())) and "on" in step:
        return round(row(step, time.time())["at"] - time.time())
    if LATER.fullmatch(bare) or LATER.fullmatch(said):
        return SNOOZE
    m = IN.fullmatch(re.sub(r"\b(\w+) more (?=minutes?\b|hours?\b|mins?\b)", r"\1 ", bare))
    seconds = m and reflex.seconds(m["span"])
    return round(seconds) if seconds and 60 <= seconds <= 86400 else None
