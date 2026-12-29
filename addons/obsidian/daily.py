"""Which file today's note is, by Obsidian's own settings in the vault, and what a new one begins with.

Obsidian names it with a date pattern of moment.js. What is not certain, such as a week that depends on the language, is refused: a second note for the same day would be worse.
"""
import json
import os
import re

MONTHS = "January February March April May June July August September October November December".split()
DAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
PIECE = re.compile(r"\[([^\[\]]*)\]|\\(.)|(Mo|MMMM|MMM|MM|M|Do|DDDo|DDDD|DDD|DD|D|dddd|ddd|dd|do|d|w[ow]?|W[oW]?|Qo?|Y{4,6}|YY|y{1,4}|yo|G{4,5}|GG|g{4,5}|gg|"
                   r"e|E|HH?|hh?|kk?|mm?|ss?|A|a|S{1,9}|x|X|zz?|ZZ?|LTS|LT|L{1,4}|l{1,4}|N{1,5})|(.)", re.S)          # the pieces that moment.js knows. Those that are missing below are refused
NAMED = {"MMMM", "MMM", "dddd", "ddd", "dd", "Do", "Mo", "Qo", "A", "a"}         # these are other words in another language
OPEN = "Open today's note in Obsidian once, and then say it again"


def th(n):
    return f"{n}{'th' if 10 < n % 100 < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def written(now, pattern):
    """The date as moment.js writes it, in English."""
    year, week, day = now.isocalendar()
    of_year, quarter, hour = now.timetuple().tm_yday, (now.month + 2) // 3, now.hour % 12 or 12
    have = {"YYYY": f"{now.year:04}", "YY": f"{now.year % 100:02}", "Q": str(quarter), "Qo": th(quarter), "MMMM": MONTHS[now.month - 1], "MMM": MONTHS[now.month - 1][:3], "MM": f"{now.month:02}", "M": str(now.month), "Mo": th(now.month),
            "DDDD": f"{of_year:03}", "DDD": str(of_year), "DD": f"{now.day:02}", "D": str(now.day), "Do": th(now.day), "dddd": DAYS[day - 1], "ddd": DAYS[day - 1][:3], "dd": DAYS[day - 1][:2],
            "GGGG": f"{year:04}", "GG": f"{year % 100:02}", "WW": f"{week:02}", "W": str(week), "E": str(day), "HH": f"{now.hour:02}", "H": str(now.hour), "hh": f"{hour:02}", "h": str(hour),
            "mm": f"{now.minute:02}", "m": str(now.minute), "ss": f"{now.second:02}", "s": str(now.second), "A": "PM" if now.hour > 11 else "AM", "a": "pm" if now.hour > 11 else "am"}

    def piece(m):
        if m[3] is None:
            return m[1] if m[1] is not None else m[2] or m[4]
        if m[3] not in have:
            raise RuntimeError(f"Your vault names or fills daily notes with {m[3]}, a kind of date I cannot work out. {OPEN}")
        return have[m[3]]
    return PIECE.sub(piece, pattern)


def named(pattern):
    """Does it have words in it, which are others when Obsidian speaks another language?"""
    return any(m[3] in NAMED for m in PIECE.finditer(pattern))


def read(root, *names):
    """A settings file of the vault, or nothing. One that is there and cannot be read is no reason to guess."""
    path = os.path.join(root, ".obsidian", *names)
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        raise RuntimeError(f"I could not read {names[-1]} in the vault's settings, so I changed nothing")


def text(x):
    return x.strip() if isinstance(x, str) else ""


def usual(root):
    """The folder in which Obsidian makes new notes: the one from the settings if it is there, else the top."""
    app = read(root, "app.json")
    folder = text(app.get("newFileFolderPath")).strip("/") if isinstance(app, dict) and app.get("newFileLocation") == "folder" else ""
    return folder if folder and os.path.isdir(os.path.join(root, folder)) else ""


def settings(root):
    """(folder, pattern, template) for daily notes: those of the add-on Periodic Notes if it is on, else Obsidian's own."""
    if not os.path.isdir(os.path.join(root, ".obsidian")):
        raise RuntimeError("I found no Obsidian settings in that vault, so I do not know where its daily notes are. Open it in Obsidian once")
    on, got = read(root, "community-plugins.json"), None
    if isinstance(on, list) and "periodic-notes" in on:
        got = read(root, "plugins", "periodic-notes", "data.json")
        got = got if isinstance(got, dict) else {}
        some = got.get("calendarSets")
        if isinstance(some, list):              # its newer versions
            got = next((x.get("day") for x in some if isinstance(x, dict) and x.get("id") == got.get("activeCalendarSet")), None)
        else:
            got = got.get("daily")
        got = got if isinstance(got, dict) and got.get("enabled") else None
    own = not got                               # Periodic Notes makes its folder itself. Obsidian does not, and without one it takes that for new notes
    got = got or read(root, "daily-notes.json")
    got = got if isinstance(got, dict) else {}
    folder = text(got.get("folder")).strip("/")
    if own and not folder:
        folder = usual(root)
    elif own and not os.path.isdir(os.path.join(root, folder)):
        raise RuntimeError("The folder that Obsidian's settings name for daily notes is not in your vault. Make it, or choose another one in Obsidian")
    return folder, text(got.get("format")) or "YYYY-MM-DD", text(got.get("template") or got.get("templatePath")).strip("/")


def begin(template, title, now):
    """What a new daily note starts with: the user's own template, filled in as Obsidian does it."""
    if "<%" in template:
        raise RuntimeError(f"Your daily note has a template that only Templater can fill in. {OPEN}")
    template = re.sub(r"(?i)\{\{title\}\}", lambda m: title, template)
    return re.sub(r"(?i)\{\{(date|time)(?::(.*?))?\}\}", lambda m: written(now, m[2] or ("YYYY-MM-DD" if m[1].casefold() == "date" else "HH:mm")), template)
