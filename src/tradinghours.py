"""What the brain is told with a question whose answer changes by the hour, and with no other: when the US stock exchanges trade, by their published calendar and worked out on this PC. No model, no internet.

    facts(text, now)     the days around now as a line for the brain, when he asks about them. Else nothing
    rule(text)           that, and for a price, a rate or a score: not from memory

NYSE and Nasdaq: 9:30 AM to 4 PM in New York, 1 PM on the days before or after some holidays. What nobody can work out is a day of mourning or a halt.
New York is worked out from UTC by the American rule for summer time: Windows has no list of time zones that Python could read. now is a time stamp, so where he is does not matter.
Other exchanges, crypto and futures have other hours: they are left to the brain.
"""
import datetime as dt
import re
import time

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
ABOUT = re.compile(r"(?i)\b(?:stock ?markets?|stock exchanges?|nyse|nasdaq|wall street|shares|stocks?|markets?|b\u00f6rse|bourse|bolsa|borsa|beurs|aktien|acciones)\b")
WHENEVER = re.compile(r"(?i)\b(?:open|opens|closed?|closes|closing|hours|trad(?:e|es|ing)|half[- ]day|too late|still (?:buy|sell|trade|time)|holiday|offen|ge\u00f6ffnet|geschlossen|abierta|cerrada|ouverte|ferm\u00e9e|aberta|fechada|aperta|chiusa)\b")
ELSEWHERE = re.compile(r"(?i)\b(?:tokyo|tse|nikkei|london|lse|ftse|frankfurt|xetra|dax|hong kong|hang seng|shanghai|shenzhen|toronto|tsx|sydney|asx|euronext|paris|milan|madrid|zurich|mumbai|nse|bse|indian?|japan\w*|chinese|china|german\w*|european?|canad\w*|australian?|crypto|futures|forex|farmers['\u2019]?|flea|super|fish|page|tab|window|app|alert)\b")


def clock(minutes):
    h, m = divmod(minutes, 60)
    return f"{(h - 1) % 12 + 1}{f':{m:02}' if m else ''} {'AM' if h < 12 else 'PM'}"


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
