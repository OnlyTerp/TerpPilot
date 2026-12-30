"""When the US stock exchanges trade, by their published calendar and worked out on this PC. No model, no internet.

    answer(text, now)    what is said to "is the stock market open?", or nothing: then it is for the brain
    facts(text, now)     the same calendar as a line for the brain, when his words touch it in some other way
    rule(text)           that, and for a price, a rate or a score that nowfacts.py does not know as one: not from memory

NYSE and Nasdaq: 9:30 AM to 4 PM in New York, 1 PM on the days before or after some holidays. What nobody can work out is a day of mourning or a halt.
New York is worked out from UTC by the American rule for summer time: Windows has no list of time zones that Python could read. now is a time stamp, so where he is does not matter;
his own clock is only used to add what that is for him. Other exchanges, crypto and futures have other hours: they are left to the brain.
"""
import datetime as dt
import re
import time

import tongue
import when

DAY = dt.timedelta(1)
OPENS, CLOSES, EARLY = 9 * 60 + 30, 16 * 60, 13 * 60
UTC = dt.timezone.utc


# ---- the calendar ---------------------------------------------------------------
def nth(year, month, weekday, n):
    """The nth Monday (0) and so on of a month, from its end with a negative n."""
    if n > 0:
        first = dt.date(year, month, 1)
        return first + DAY * ((weekday - first.weekday()) % 7 + 7 * (n - 1))
    last = dt.date(year + month // 12, month % 12 + 1, 1) - DAY
    return last - DAY * ((last.weekday() - weekday) % 7 + 7 * (-n - 1))


def easter(year):
    a, b, c = year % 19, year // 100, year % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    k = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * k) // 451
    month, day = divmod(h + k - 7 * m + 114, 31)
    return dt.date(year, month, day + 1)


def holidays(year):
    """The weekdays of a year without trading. One on a Sunday is kept on Monday, one on a Saturday on Friday, but New Year's Day on a Saturday is not kept at all: that Friday ends the year."""
    out = {nth(year, 1, 0, 3): "Martin Luther King Day", nth(year, 2, 0, 3): "Presidents' Day", easter(year) - 2 * DAY: "Good Friday", nth(year, 5, 0, -1): "Memorial Day",
           nth(year, 9, 0, 1): "Labor Day", nth(year, 11, 3, 4): "Thanksgiving"}
    for month, day, name in ((1, 1, "New Year's Day"), (6, 19, "Juneteenth"), (7, 4, "Independence Day"), (12, 25, "Christmas")):
        d = dt.date(year, month, day)
        if d.weekday() == 5 and month == 1 or month == 6 and year < 2022:
            continue
        out[d - DAY if d.weekday() == 5 else d + DAY if d.weekday() == 6 else d] = name
    return out


def closed(day):
    """Why there is no trading on this day, or nothing."""
    return "the weekend" if day.weekday() > 4 else holidays(day.year).get(day, "")


def hours(day):
    """(opens, closes) in minutes of the day in New York, or None."""
    if closed(day):
        return None
    early = (day.month, day.day) in ((7, 3), (12, 24)) or day == nth(day.year, 11, 3, 4) + DAY
    return OPENS, EARLY if early else CLOSES


# ---- the clock in New York -------------------------------------------------------
def shift(stamp):
    """Hours from UTC: summer time from the second Sunday in March to the first in November, at two in the night there."""
    t = dt.datetime.fromtimestamp(stamp, UTC).replace(tzinfo=None)
    a, b = (dt.datetime.combine(nth(t.year, m, 6, n), dt.time(h)) for m, n, h in ((3, 2, 7), (11, 1, 6)))
    return -4 if a <= t < b else -5


def there(stamp):
    return dt.datetime.fromtimestamp(stamp, UTC).replace(tzinfo=None) + dt.timedelta(hours=shift(stamp))


def stamp(day, minutes):
    """That time on that day in New York. The clocks change on Sundays at two, so no hour of trading is in doubt."""
    t = (dt.datetime.combine(day, dt.time()) + dt.timedelta(minutes=minutes)).replace(tzinfo=UTC).timestamp()
    return t - 3600 * shift(t + 5 * 3600)


def after(now):
    """The day of the next opening."""
    t = there(now)
    d = t.date()
    while not (h := hours(d)) or d == t.date() and t.hour * 60 + t.minute >= h[0]:
        d += DAY
    return d


def trading(now):
    """Until which minute of the day in New York the exchanges trade now, or None."""
    t = there(now)
    h = hours(t.date())
    return h[1] if h and h[0] <= t.hour * 60 + t.minute < h[1] else None


# ---- his words ---------------------------------------------------------------------
MARKET = r"(?:the )?(?:(?:us|u\.s\.|american|new york) )?(?:stock markets?|stock exchanges?|share market|markets?|stocks|nyse|nasdaq|wall street)"
DAYNAMES = "monday|tuesday|wednesday|thursday|friday|saturday|sunday"
HOLIDAY = {"new year's eve": (12, 31), "new year's day": (1, 1), "new year's": (1, 1), "christmas eve": (12, 24), "christmas day": (12, 25), "christmas": (12, 25), "boxing day": (12, 26), "juneteenth": (6, 19),
           "independence day": (7, 4), "the fourth of july": (7, 4), "the 4th of july": (7, 4), "good friday": None, "easter monday": None, "memorial day": None, "labor day": None, "thanksgiving": None,
           "thanksgiving day": None, "black friday": None, "martin luther king day": None, "mlk day": None, "presidents day": None, "presidents' day": None}
MONTHS = "|".join(when.MONTHS)
ON = rf"(?P<day>today|tomorrow|(?:on )?(?:this |the coming )?(?:{DAYNAMES})|(?:on )?(?:{'|'.join(map(re.escape, HOLIDAY))})|(?:on )?(?:{MONTHS}) \d{{1,2}}(?:st|nd|rd|th)?|(?:on )?the \d{{1,2}}(?:st|nd|rd|th)? of (?:{MONTHS}))"
NOW = r"(?:right now|now|at the moment|currently|yet|already|still)"
RULES = [(kind, re.compile(rule)) for kind, rule in (
    ("is", rf"(?:is|are) {MARKET} (?:(?:still|already|currently|even|actually|now) )?(?P<what>open|closed|trading|shut)(?: for (?:trading|business))?(?: {NOW})?(?: {ON})?(?: {NOW})?"),
    ("is", rf"(?:does|do|will) {MARKET} (?P<what>open|trade|close) {ON}"),
    ("did", rf"(?:did|has|have|is|are) {MARKET} (?:already )?(?P<what>opened|open|closed|close)(?: (?:yet|already))(?: today)?"),
    ("when", rf"(?:when|what time|at what time|how late) (?:does|do|did|will|is|are) {MARKET} (?P<what>opening|open|closing|close|start|shut)(?: (?:again|next))?(?: {ON})?"),
    ("left", rf"how (?:long|much (?:longer|time)(?: is left)?)(?: is it| do i have| do we have)? (?:until|till|til|before) {MARKET} (?P<what>opens|closes)(?: again)?(?: today)?"),
    ("left", rf"how (?:long|much longer) (?:is|are|will) {MARKET} (?:be )?(?:still )?(?P<what>open)(?: today)?"),
    ("day", rf"is (?P<day>today|tomorrow|(?:this )?(?:{DAYNAMES})) a (?P<what>trading day|(?:stock )?market holiday)"),
    ("hours", rf"(?:what are|what're) (?:the )?(?:us )?(?:stock market|market|nyse|nasdaq|trading) hours(?: {ON})?"))]
FRONT = re.compile(r"^(?:(?:hey|ok|okay|so|and|um|uh|well|please|quick question|terp(?: ?pilot)?|do you know|can you tell me|could you tell me|tell me)\b,? ?)+")
BACK = re.compile(r"(?:,? (?:please|thanks|thank you|man|bro|dude))+$")
ABOUT = re.compile(r"(?i)\b(?:stock ?markets?|stock exchanges?|nyse|nasdaq|wall street|shares|stocks?|markets?|b\u00f6rse|bourse|bolsa|borsa|beurs|aktien|acciones)\b")
WHENEVER = re.compile(r"(?i)\b(?:open|opens|closed?|closes|closing|hours|trad(?:e|es|ing)|half[- ]day|too late|still (?:buy|sell|trade|time)|holiday|offen|ge\u00f6ffnet|geschlossen|abierta|cerrada|ouverte|ferm\u00e9e|aberta|fechada|aperta|chiusa)\b")
ELSEWHERE = re.compile(r"(?i)\b(?:tokyo|tse|nikkei|london|lse|ftse|frankfurt|xetra|dax|hong kong|hang seng|shanghai|shenzhen|toronto|tsx|sydney|asx|euronext|paris|milan|madrid|zurich|mumbai|nse|bse|indian?|japan\w*|chinese|china|german\w*|european?|canad\w*|australian?|crypto|futures|forex|farmers['\u2019]?|flea|super|fish|page|tab|window|app|alert)\b")


def date(said, here):
    """Which day he names. here: today where he is."""
    said = re.sub(r"^(?:on )?(?:this |the coming )?", "", said) if not said.startswith("the ") else said
    if said in ("today", "tomorrow"):
        return here + DAY * (said == "tomorrow")
    if said in when.DAYS:
        return here + DAY * ((when.DAYS.index(said) - here.weekday()) % 7)
    year = here.year
    if said in HOLIDAY:
        def of(y):
            if fixed := HOLIDAY[said]:
                return dt.date(y, *fixed)
            thanks = nth(y, 11, 3, 4)
            return {"good friday": easter(y) - 2 * DAY, "easter monday": easter(y) + DAY, "memorial day": nth(y, 5, 0, -1), "labor day": nth(y, 9, 0, 1), "thanksgiving": thanks, "thanksgiving day": thanks, "black friday": thanks + DAY,
                    "martin luther king day": nth(y, 1, 0, 3), "mlk day": nth(y, 1, 0, 3)}.get(said) or nth(y, 2, 0, 3)
    else:
        month, number = re.search(MONTHS, said)[0], int(re.search(r"\d+", said)[0])
        of = lambda y: dt.date(y, when.MONTHS.index(month) + 1, number)
    return of(year) if of(year) >= here else of(year + 1)


def clock(minutes):
    h, m = divmod(minutes, 60)
    return f"{(h - 1) % 12 + 1}{f':{m:02}' if m else ''} {'AM' if h < 12 else 'PM'}"


def span(seconds):
    h, m = divmod(max(1, round(seconds / 60)), 60)
    return " and ".join(f"{n} {word}{'s' * (n != 1)}" for n, word in ((h, "hour"), (m, "minute")) if n)


def told(day, minutes, now, local, named=False):
    """That time as he hears it: the one in New York, and his own where that is another one. named: the day was said already."""
    at = stamp(day, minutes)
    mine, here = local(at), local(now)
    today = dt.date(here.tm_year, here.tm_mon, here.tm_mday)
    his = dt.date(mine.tm_year, mine.tm_mon, mine.tm_mday)
    called = lambda d: "" if d == today else " tomorrow" if d == today + DAY else f" on {when.DAYS[d.weekday()].capitalize()}" + (f", {when.MONTHS[d.month - 1].capitalize()} {d.day}" if (d - today).days > 6 else "")
    there_ = "" if named else called(day)
    if (mine.tm_hour * 60 + mine.tm_min, his) == (minutes, day):
        return clock(minutes) + there_
    return f"{clock(minutes)} New York time{there_}, {clock(mine.tm_hour * 60 + mine.tm_min)}{'' if his == day else f' on {when.DAYS[his.weekday()].capitalize()}'} here"


def answer(text, now=None, local=time.localtime):
    if tongue.code != "en" or len(text) > 120:
        return None
    t = BACK.sub("", FRONT.sub("", " ".join(re.sub(r"[?!.,]+(?= |$)", "", text.casefold().replace("\u2019", "'")).split())))
    kind, m = next(((k, m) for k, rule in RULES if (m := rule.fullmatch(t))), (None, None))
    if not m:
        return None
    now = time.time() if now is None else now
    d, here = m.groupdict(), local(now)
    today, ny = dt.date(here.tm_year, here.tm_mon, here.tm_mday), there(now)
    what, end = d["what"] if "what" in d else "", trading(now)
    day = None
    if d.get("day"):
        try:
            day = date(d["day"], today)
        except ValueError:                      # February 30
            return None
        if not dt.timedelta(0) <= day - ny.date() < dt.timedelta(400) or d["day"] == "today" and day != ny.date():
            day = None                          # his today is not the one in New York: what counts is how it is now
    called = day and ("today" if day == today else "on " + when.DAYS[day.weekday()].capitalize() + (f", {when.MONTHS[day.month - 1].capitalize()} {day.day}," if (day - today).days > 6 else ""))
    shuts = t.startswith("how late") or what in ("closed", "close", "closing", "closes", "shut", "market holiday", "stock market holiday")
    again = after(now)
    if kind == "hours" and not day:
        return "US stocks trade 9:30 AM to 4 PM New York time, Monday to Friday. " + (f"Now they are open until {told(ny.date(), end, now, local)}." if end else f"They open next at {told(again, OPENS, now, local)}.")
    if day and (day != ny.date() or kind in ("day", "hours") or what in ("open", "trade", "trading", "close") and kind == "is" and not end and hours(day) and ny.hour * 60 + ny.minute < OPENS):
        if why := closed(day):                  # another day than today
            yes = "Yes" if shuts and kind in ("is", "day") else "No"
            return f"{yes}, the US stock market is closed {called} for {why}." if kind in ("is", "day") else f"It doesn't open {called}: the US stock market is closed for {why}."
        a, b = hours(day)
        half = " It closes early that day." if b == EARLY else ""
        if kind == "when":
            return f"The US stock market {'closes' if shuts else 'opens'} at {told(day, b if shuts else a, now, local)}." + half
        yes = "" if kind == "hours" else ("No, " if shuts else "Yes, ")
        return f"{yes}{'the' if yes else 'The'} US stock market trades {called} until {told(day, b, now, local, True)}." + half
    if kind == "when" or kind == "left":
        if shuts and not end and day:
            return f"It closed at {told(ny.date(), hours(day)[1], now, local)} already." if hours(day) and ny.hour * 60 + ny.minute >= hours(day)[1] else f"The US stock market closes at {told(day, hours(day)[1], now, local)}." if hours(day) else None
        to, minutes = (again, OPENS) if not shuts and not (kind == "left" and what == "open") else (ny.date(), end) if end else (None, None)
        if what == "open" and kind == "when" and end and day:
            return f"It opened at {told(day, OPENS, now, local)} and trades until {told(day, end, now, local)}."
        if to is None:
            return f"The US stock market is closed. It opens at {told(again, OPENS, now, local)}." if kind == "left" else f"The US stock market closes at {told(again, hours(again)[1], now, local)}."
        left = f"{span(stamp(to, minutes) - now)}, at " if kind == "left" and stamp(to, minutes) - now < 86400 else ""
        if left:
            return f"{left[0].upper()}{left[1:]}{told(to, minutes, now, local)}."
        return f"The US stock market {'closes' if minutes == end else 'opens'} at {told(to, minutes, now, local)}." + (" It closes early today." if minutes == EARLY else "")
    if end:                                     # is it open, did it open
        return f"{'No, the US stock market is open' if shuts else 'Yes, the US stock market is open'} until {told(ny.date(), end, now, local)}." + (" It closes early today." if end == EARLY else "")
    h = hours(ny.date())
    before = bool(h) and ny.hour * 60 + ny.minute < OPENS
    why = closed(ny.date()) if not h else ""
    if kind == "did":
        yes = "Not yet" if before else "Yes" if shuts else "No" if not h else "It has closed again"
    else:
        yes = "Yes" if shuts else "No"
    return f"{yes}, the US stock market is closed{f' for {why}' if why else ''}. It opens at {told(again, OPENS, now, local)}." if yes[0] in "YN" else f"{yes}. The US stock market opens next at {told(again, OPENS, now, local)}."


def facts(text, now=None):
    """The calendar for the brain, or nothing when his words have nothing to do with it."""
    if not ABOUT.search(text or "") or not WHENEVER.search(text) or ELSEWHERE.search(text):
        return ""
    now = time.time() if now is None else now
    t, end = there(now), trading(now)
    out = []
    for n in range(7):
        d = t.date() + n * DAY
        h = hours(d)
        out.append(f"{d:%a %b} {d.day} " + (f"{clock(h[0])}-{clock(h[1])}" if h else f"closed ({closed(d)})"))
    later = [(d, h) for n in range(7, 366) if not (h := hours(d := t.date() + n * DAY)) and d.weekday() < 5 or h and h[1] == EARLY]
    return (f"\nUS stock exchanges, worked out from their calendar just now, so do not go by memory: in New York it is {t:%A, %B} {t.day}, {clock(t.hour * 60 + t.minute)}, and they are "
            + (f"OPEN until {clock(end)}" if end else f"CLOSED until {after(now):%A} {clock(OPENS)}") + f". New York times: {'; '.join(out)}. Later: {'; '.join(f'{d:%a %b} {d.day}, {d.year} ' + ('until 1 PM' if h else f'closed ({closed(d)})') for d, h in later)}.")


THINGS = r"bitcoins?|btc|ether(?:eum)?|eth|solana|doge(?:coin)?s?|xrp|crypto|coins?|tokens?|shares?|stocks?|gold|silver|platinum|oil|dollars?|euros?|pounds?|yen|pesos?|francs?|rupees?|usd|eur|gbp"
MOVES = re.compile(rf"(?i)\b(?:prices?|exchange rate|interest rate|(?:what(?:'s| is)|final|the) score|who(?:'s| is) winning)\b|\b(?:{THINGS})\b.*\b(?:costs?|worth|rate|at|for|in|get|pay|buy)\b|\b(?:costs?|worth|rate|how (?:much|many)|convert|pay|buy|get)\b.*\b(?:{THINGS})\b")


def rule(text):
    return facts(text) + ("\nTake a current price, rate or score, also for a sum, from what the talk, this window or a page you read earlier says; that counts, also when it is some minutes old. Say that it is from before, for example from a minute ago. If it stands nowhere, look it up or say that you do not know it: never one from memory, an assumption or an example." if MOVES.search(text or "") else "")
