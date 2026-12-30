"""What a page's own list is, and which thing in it he means: "open the first one", "play the most watched one", "the second in the left list", "save next to the red bike", "the blue button", "close that".

There is one answer to it, here, and everything that picks from a page asks for it: reflex.py, playit.py, trail.py, results.py, reader.py and the line that helps the planner.

    lists(rows, url)       every list on the page, each with its things, its heading and its side
    own(rows, url)         the one he means when he only says "the first one", or None when two could be meant
    choose(groups, ...)    the thing: by number, by what is written on it (price, age, views, length ...), on a side, under a heading
    Pagelist               the add-on: his words, and the press

A list is found by what repeats: links of one form, or buttons of one kind, that stand under each other or in rows. What stands at another side of the page, or under a heading of its own, is another list:
a shelf of recommendations is no part of the results, however much its things look the same. Adverts are none of his things. Where it does not come out clearly there is no answer, and the planner looks for itself."""
import functools
import re
import statistics
import unicodedata
from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass, field, replace
from urllib.parse import parse_qsl, urljoin, urlsplit

import page as pages
import reflex
import pointing
import small
import words
from pc import Trouble
from pilot import Unsure

PRESS = {"Button", "Hyperlink", "MenuItem", "SplitButton", "TabItem", "ListItem", "DataItem"}


# ---- one thing ------------------------------------------------------------------------
@dataclass(eq=False)
class Thing:
    """One thing of a list: row is what opens it, rows all that is written on it."""
    row: dict
    n: int                          # where its row stands on the page
    title: str = ""
    to: str = ""                    # where it leads
    rows: list = field(default_factory=list, repr=False)
    ad: bool = False

    @property
    def text(self):
        return "\n".join(r["label"] for r in self.rows if r["label"])


@dataclass(eq=False)
class Group:
    things: list
    head: str = ""
    weight: float = 0
    left: int = 0
    right: int = 0
    heads: dict = field(default_factory=dict, repr=False)       # for a table: the names of its columns, by their left edge
    headed: bool = False            # do their names stand in headings?
    alike: bool = False             # the same words on each: "Add to cart"
    announce: bool = False          # name it before opening, not after


middle = lambda r: (r["at"][1] + r["at"][3]) / 2
real = lambda r: r["at"][2] - r["at"][0] > 1 and r["at"][3] - r["at"][1] > 1
MORE_LIKE = re.compile(r"(?i)\b(?:also|similar|related|recommended|suggest\w*|recently viewed|trending|popular|most read|most viewed|sponsored|who to follow|you (?:may|might)|for you|more (?:from|like|to)|people|watch ?list|library|chapters|\u00e4hnliche|empfohlen|auch|similaires|recommand\w*|relacionad\w*|recomendad\w*|consigliat\w*)\b")


@functools.lru_cache(8192)
def letters(text):
    return re.sub(r"[\W_]+", "", str(text or "").casefold())


@functools.lru_cache(8192)
def nameless(text):
    """Is this no name, but a count, a price, a time or a word such as Share?"""
    import results
    text = " ".join(str(text).split())
    left = results.MONEY.sub(" ", text) if results.MONEY.search(text) else text
    return (len(re.findall(r"[^\W\d_]", left)) < (2 if left == text else 5) and not re.fullmatch(r"v?\d+(?:\.\d+)+\w*", text) or left != text and bool(results.MONEY.match(text)) or bool(NO_NAME.fullmatch(text)) or bool(DEEDS.fullmatch(text)))


UNIT_WORDS = r"(?:views?|viewers?|plays?|points?|comments?|replies|likes?|ratings?|reviews?|votes?|stars?|followers?|subscribers?|results?|items?|posts?|downloads?|min(?:utes?)? read|answers?|sold|left)"
AGE = r"(?:just now|now|yesterday|today|(?:posted |updated |released |streamed |edited )?(?:\d+|an?|one) ?(?:s|secs?|seconds?|m|mins?|minutes?|h|hrs?|hours?|d|days?|w|wks?|weeks?|mo|months?|y|yrs?|years?)\.?(?: ago)?)"
NO_NAME = re.compile(r"(?i)\W*\d[\d.,]* ?[kKMB]?\+? " + UNIT_WORDS + r"|" + AGE + r"|\d[.,]\d (?:out of|of|von|sur|de|su) \d.*|(?:(?:user|customer|average) )?rating,? \d.*|scored \d.*|price, product page.*|shop on \w+(?: opens in .*)?|[+] ?\d.*|\d[\d.,]* ?[kKmM]? (?:viewers?|views?|comments?|likes?) (?:for|on|of) .*")
DEEDS = re.compile(r"(?i)\W*(?:share|save|like|reply|repost|follow(?:ing)?|subscribe|buy|bid|book|select|edit|delete|remove|rename|view|open|more(?: options)?|hide|flag|report|comments?|add(?: to (?:cart|basket|bag|list|queue))?|watch later|action menu|play|pause|upvote|downvote|vote|quiz|notes?|release notes|message|reviews?|about this result|view deal|not starred|star|read more|learn more|details|see more|next|previous|menu)\W*")


def shapes(urls, here):
    """{address: its form}, the same one for all of one kind: how deep it goes, and the words in it that many of them share. All that lead to other sites are one kind."""
    home, cut = urlsplit(here or ""), {}
    for url in urls:
        a = urlsplit(url)
        cut[url] = None if site(a) != site(home) else ([x for x in a.path.split("/") if x], tuple(sorted(k for k, v in parse_qsl(a.query) if re.fullmatch(r"(?i)\w*id|v|item|story", k))), (a.hostname or "").removeprefix("www."))
    under, asked = {}, {}
    for url, c in cut.items():
        for n, x in enumerate(c[0] if c else ()):
            (under if n + 1 < len(c[0]) else asked).setdefault((n, x), set()).add(c[0][n + 1] if n + 1 < len(c[0]) else url)
    # "product" has many below it and is a kind; "maya" has only her own page
    form = lambda c: tuple(x if not re.search(r"\d" if n + 1 < len(c[0]) else r"[\d_%+-]", x) and len((under if n + 1 < len(c[0]) else asked).get((n, x), ())) > 2 else "*" for n, x in enumerate(c[0]))
    return {url: ("elsewhere",) if c is None else (*form(c), () if "*" in form(c) else c[1]) for url, c in cut.items()}


def site(a):
    host = (a.hostname or "").removeprefix("www.").removeprefix("m.")
    return ".".join(host.split(".")[-3 if re.search(r"\.(?:co|com|org|net|ac|gov)\.\w\w$", host) else -2:])


def same(url, here):
    """An address without what only says where he came from or which part of the page."""
    a = urlsplit(urljoin(here or "", url))
    if re.search(r"\d{5}", a.path):         # that is its number, and what comes behind it only which colour or which seller
        return (a.hostname or "").removeprefix("www."), a.path.rstrip("/"), ()
    return (a.hostname or "").removeprefix("www."), a.path.rstrip("/"), tuple(sorted(kv for kv in parse_qsl(a.query) if not re.match(r"(?i)utm_|ref|qid|sr$|si$|pp$|t$|fbclid|gclid", kv[0])))


# ---- the lists -------------------------------------------------------------------------
def anchors(rows, here):
    """{kind: [(place, row)]}: what could be the names of things, each address once with the best of its rows."""
    kinds, links, latest = {}, {}, {}
    for n, r in enumerate(rows):
        if r["role"] not in PRESS or not real(r) or r.get("win"):
            continue
        url = str(r.get("value") or "")
        if r["role"] == "Hyperlink":
            if not re.match(r"https?://", url) or "#" in url and url.split("#")[0] == (here or "").split("#")[0]:
                kinds.setdefault(("script",), []).append((n, r))
                continue
            key = same(url, here)
            key = latest.get(key, key)
            old = links.get(key)
            # its picture, its name and its time lead to the same place: the name counts, and it stands where the first of them stood
            # A second link in a sidebar must not move the original result to the top.
            if old and n - old[-1] < 40 and r["at"][3] >= rows[old[0]]["at"][1] - 40 and len({x["value"] for x in rows[old[-1] + 1:n] if x["role"] == "Hyperlink" and x["value"] != url and abs(x["at"][0] - rows[old[-1]]["at"][0]) <= 5}) < 2:
                old.append(n)
                continue
            if old:
                first = key[0] if key in latest.values() else key
                key = latest[first] = (first, n)         # the same address once more somewhere else on the page is another thing there
            links[key] = [n]
        elif r["role"] in ("ListItem", "DataItem"):
            if r["label"] and r.get("selected") is not None:          # one that can be chosen, and not only a line of text
                kinds.setdefault((r["role"],), []).append((n, r))
        else:
            word = letters(r["label"]) if DEEDS.fullmatch(r["label"] or "") else "" if r["label"] else "-"
            kinds.setdefault((r["role"], word), []).append((n, r))
    form = shapes({rows[n]["value"] for ns in links.values() for n in ns}, here)
    for key, ns in links.items():
        picture = lambda n: any(rows[m]["role"] == "Image" and pages.inside(rows[m]["at"], rows[n]["at"]) for m in range(n + 1, min(len(rows), n + 3)))
        best = max(ns, key=lambda n: (not nameless(rows[n]["label"]) and not re.match(r"https?://", rows[n]["label"]), "#" not in rows[n]["value"], not picture(n), not re.fullmatch(r"v?\d+(?:\.\d+)+", rows[n]["label"]), min(len(rows[n]["label"]), 10) if not nameless(rows[n]["label"]) else 0, -n))
        url = rows[best]["value"]
        rows[best]["top"] = min(rows[n]["at"][1] for n in ns), min(rows[n]["at"][0] for n in ns)
        kinds.setdefault(("link", *form[url]), []).append((best, rows[best]))
    return {k: sorted(v, key=lambda x: x[0]) for k, v in kinds.items()}


def blocks(kinds, rows):
    """Cards are drawn one as wide as the other, and names in headings one as high as the other and in one line, wherever they lead: "tools/..." and "3d/..." of one shop are one list. Only where the steps
    between them do not become less even by it."""
    wide, over = {}, {}
    for k, some in kinds.items():
        big = titles(rows, some) if k[0] == "link" else ()
        for n, r in some:
            if n in big:
                over.setdefault((r["at"][0] // 4, (r["at"][3] - r["at"][1]) // 4), []).append((n, r, k))
    for k, some in kinds.items():
        for n, r in some if k[0] == "link" else ():
            if r["at"][2] - r["at"][0] >= 120 and not nameless(r["label"]):
                wide.setdefault(r["at"][2] - r["at"][0], []).append((n, r, k))
    for w in sorted(wide):                      # one pixel more or less is the same width
        if w - 1 in wide and w in wide:
            wide[w - 1] += wide.pop(w)
    spots = lambda some: even([(x[1]["at"][0], x[1]["at"][1]) for x in some])[0]
    for some in [*wide.values(), *over.values()]:
        some = [x for x in some if any(x[1] is r for _, r in kinds[x[2]])]          # some can have gone to others already
        of = Counter(k for *_, k in some)
        if len(some) < 4 or len(of) < 2 or len({r["at"][0] for _, r, _ in some}) > .5 * len(some) + 1:
            continue
        main = of.most_common(1)[0][0]
        tall = statistics.median(r["at"][3] - r["at"][1] for _, r, k in some if k == main)
        some = [x for x in some if x[2] == main or .6 * tall <= x[1]["at"][3] - x[1]["at"][1] <= 1.6 * tall]
        if spots(some) + .1 < spots([x for x in some if x[2] == main]):
            continue
        mine = {n for n, *_ in some}
        for k in of:
            kinds[k] = [x for x in kinds[k] if x[0] not in mine]
        kinds[main] = sorted(kinds[main] + [(n, r) for n, r, _ in some], key=lambda x: x[0])
    return {k: v for k, v in kinds.items() if v}


def edge(group):
    """The place across the page of each of them, by its left side, or by its middle where that comes out more even."""
    pin = lambda r: r["top"][1] if "top" in r and 0 < r["at"][0] - r["top"][1] <= 40 else r["at"][0]          # a little pin before the name
    lefts = [pin(r) for _, r in group]
    mids = [(r["at"][0] + r["at"][2]) // 2 for _, r in group]
    near = lambda xs: len({round(x / 8) for x in xs})
    return mids if near(mids) * 1.5 < near(lefts) else lefts


def runs(group):
    """Cut into what stands together: a list, or a grid that is read row by row. The things at the side come before or after all the others."""
    xs, columns = edge(group), []
    if len(group) > 3 and len({round(x / 8) for x in xs}) > .5 * len(xs):       # no two begin at one place: then only what stands below each other goes together
        out = [[group[0]]]
        for a, b in zip(group, group[1:]):
            out[-1].append(b) if b[1]["at"][1] >= a[1]["at"][3] - 4 else out.append([b])
        if len(out) < .4 * len(group):
            return out
    for n, x in enumerate(xs):
        c = next((c for c in columns if abs(c["x"] - x) <= 7), None)
        if c is None:
            columns.append(c := dict(x=x, ns=[]))
        c["ns"].append(n)
    spans = sorted([c["ns"][0], c["ns"][-1], c["ns"]] for c in columns)
    out = []
    for a, b, ns in spans:
        last = out[-1] if out else None
        # a row of a grid with nothing more below it: beside the one before
        level = last and a == last[1] + 1 and abs(group[a][1]["at"][1] - group[a - 1][1]["at"][1]) < 40 and group[a][1]["at"][0] - group[a - 1][1]["at"][0] < 700 and len(ns) <= 2
        if last and (a < last[1] or level):
            last[1], last[2] = max(last[1], b), last[2] + ns
        else:
            out.append([a, b, list(ns)])
    return [[group[n] for n in sorted(ns)] for _, _, ns in out]


def cut_at_heads(group, rows, own_heads):
    """A heading between them that all the ones behind it stand under begins another list."""
    if len(group) < 3:
        return [group]
    out, now = [], [group[0]]
    marks = [h for h in own_heads if group[0][0] < h < group[-1][0]]
    # as many headings as things: those are their names
    if len(marks) >= .5 * (len(group) - 1):
        return [group]
    for a, b in zip(group, group[1:]):
        if any(a[0] < h < b[0] for h in marks) and sum(1 for n, _ in group if n >= b[0]) > 1:
            out.append(now)
            now = []
        now.append(b)
    out.append(now)
    return out if sum(len(p) == 1 for p in out) <= .5 * len(out) else [group]          # headings inside of each thing cut it into single ones


def named_ones(group, rows):
    """Without the small links that stand under a title and lead to the same kind of place: those side by side in one line, and those that are no headings where the others are."""
    if len(group) < 4:
        return [group]
    wide = lambda r: r["at"][2] - r["at"][0]
    w, k = Counter(wide(r) for _, r in group).most_common(1)[0]
    cards = [g for g in group if abs(wide(g[1]) - w) <= 2]
    if k > 3 and w > 150 and len(cards) >= .4 * len(group):         # cards, and the tags on them
        tall, other = statistics.median(r["at"][3] - r["at"][1] for _, r in cards), [g for g in group if not any(g is c for c in cards)]
        if other and all(wide(r) < .8 * w and r["at"][3] - r["at"][1] < .5 * tall for _, r in other):
            return [cards, other]
    tops = Counter(r["at"][1] for _, r in group)
    line = lambda g: sum(tops[y] for y in range(g[1]["at"][1] - 5, g[1]["at"][1] + 6)) > 1
    single, pairs = [g for g in group if not line(g)], [g for g in group if line(g)]
    size = lambda some: statistics.median(len(r["label"]) for _, r in some)
    if len(single) > 2 and len(pairs) > 1 and size(pairs) < .5 * size(single):
        return [single, pairs]
    # the dots for its other colours lead to the same kind of place, too
    size, words_ = (statistics.median(x) for x in zip(*(((r["at"][2] - r["at"][0]) * (r["at"][3] - r["at"][1]), len(r["label"])) for _, r in group)))
    tiny = lambda r: (r["at"][2] - r["at"][0]) * (r["at"][3] - r["at"][1]) < .15 * size and len(r["label"]) < .3 * words_
    group, small = [g for g in group if not tiny(g[1])], [g for g in group if tiny(g[1])]
    if small and len(group) > 3:
        return named_ones(group, rows) + [small]
    head = [any(rows[m].get("head") and letters(rows[m]["label"]) and (pages.inside(rows[m]["at"], r["at"]) or pages.inside(r["at"], rows[m]["at"])) for m in range(max(0, n - 3), min(len(rows), n + 5))) for n, r in group]
    high = lambda some: statistics.median(r["at"][3] - r["at"][1] for _, r in some)
    titles, others = [g for g, h in zip(group, head) if h], [g for g, h in zip(group, head) if not h]
    if len(titles) > 2 and len(others) > 1 and high(others) <= high(titles):
        return [titles, others]
    return [group]


def even(places):
    """How evenly these stand below each other, column by column: the share of steps that are one step of the list and not two. (share, the step)"""
    columns = {}
    for x, y in sorted(places):
        columns.setdefault(next((c for c in columns if abs(c - x) <= 5), x), []).append(y)
    steps = [b - a for tops in columns.values() for a, b in zip(sorted(tops), sorted(tops)[1:]) if b - a > 12]
    if not steps:
        return 0, 0
    step = statistics.median(steps) if len(steps) < 3 else statistics.median_low(sorted(steps)[:max(1, len(steps) // 2)])
    return sum(.65 * step <= x <= 1.5 * step for x in steps) / len(steps), step


def titles(rows, some):
    """The numbers of those that are a heading, or stand in one."""
    return {n for n, r in some if any(rows[m].get("head") and (pages.inside(rows[m]["at"], r["at"]) or pages.inside(r["at"], rows[m]["at"])) for m in range(max(0, n - 3), min(len(rows), n + 5)))}


def filled(part, others, rows):
    """The same list with those that lead to another kind of place and stand where one of them is missing: "Ask HN" among links to other sites, an album among the artists.
    Who made a thing and how many talk about it stand on each of them, and make the steps no more even."""
    place = lambda r: (r["at"][0], r["at"][1])
    big = titles(rows, part)
    big = big if len(big) == len(part) else set()
    tall, long_ = statistics.median(r["at"][3] - r["at"][1] for _, r in part), statistics.median(len(r["label"]) for _, r in part)
    for some in others:
        had, columns = {n for n, _ in part}, {r["at"][0] for _, r in part}
        share, step = even([place(r) for _, r in part])
        below = [(n, r) for n, r in some if n not in had and any(abs(r["at"][0] - x) <= 5 for x in columns)]
        more = [(n, r) for n, r in below if (not big or titles(rows, [(n, r)])) and r["at"][3] - r["at"][1] >= max(.7 * min(tall, 20), .5 * min(tall, 60)) and r["label"] and not nameless(r["label"]) and len(r["label"]) >= .3 * long_]
        tops = {}
        for _, r in part:
            tops.setdefault(next((x for x in tops if abs(x - r["at"][0]) <= 5), r["at"][0]), []).append(r["at"][1])
        column = lambda r: tops[min(tops, key=lambda x: abs(x - r["at"][0]))]
        off = sum(min(abs(y - r["at"][1]) for y in column(r)) < .65 * step for _, r in below)
        low, high, fits, left = min(r["at"][1] for _, r in part) - 4, max(r["at"][3] for _, r in part), [], list(more)
        while hit := next((x for x in left if .65 * step <= min(abs(y - x[1]["at"][1]) for y in column(x[1])) <= 1.5 * step), None):
            left.remove(hit), fits.append(hit), column(hit[1]).append(hit[1]["at"][1])
        for side in (lambda r: r["at"][1] < low, lambda r: r["at"][1] > high):          # one alone above the first is the name of the site, or a filter
            if sum(side(r) for _, r in fits) < 3:
                fits = [x for x in fits if not side(x[1]) or big and abs(x[1]["at"][3] - x[1]["at"][1] - tall) < 3 and titles(rows, [x]) or step < 50 and abs(x[1]["at"][3] - x[1]["at"][1] - tall) < 3 and any(abs(abs(y - x[1]["at"][1]) - step) <= .1 * step for y in column(x[1]))]
        if fits and off <= .4 * len(below) and even([place(r) for _, r in part + fits])[0] >= max(.7, share - .02):
            part = part + fits
    return sorted(part, key=lambda x: x[0])


def flowing(part):
    """Links in running text, or tags: several to a line, wherever the words end. Neither a list nor a grid."""
    lines, starts = Counter(round(middle(r) / 8) for _, r in part), Counter(round(x / 8) for x in edge(part))
    if sum(k for _, k in Counter((r["at"][2] - r["at"][0]) // 4 for _, r in part).most_common(2)) > .9 * len(part):             # all of one width, or of two: cards
        return False
    if len(part) > 20 and sum(k for _, k in starts.most_common(8)) < .7 * len(part):
        return True
    return len(part) > 5 and len(part) / len(lines) > 1.3 and len(starts) > min(12, max(6, .4 * len(part)))


def owners(kinds, rows):
    """ "godotengine / godot" in one heading: who it belongs to and its name. The name is the thing."""
    for k in [k for k in kinds if k[0] == "link"]:
        def second(n, r):
            head = next((rows[m] for m in range(max(0, n - 3), n) if rows[m].get("head") and pages.inside(r["at"], rows[m]["at"])), None)
            return head and re.match(rf"{re.escape(r['label'])}\s*/\s*\S", head["label"])
        kinds[k] = [(n, r) for n, r in kinds[k] if not (r["label"] and second(n, r))]
    return {k: v for k, v in kinds.items() if v}


def asides(kinds):
    """ "past" or "Issues" on every one of them is a list of its own, also where it leads to the same kind of place as the names."""
    out = {}
    for k, some in kinds.items():
        times = Counter(r["label"] for _, r in some if r["label"]) if k[0] == "link" and len(some) > 7 else {}
        rest = [x for x in some if times.get(x[1]["label"], 0) < 4]
        for word, many in times.items() if times else ():
            begins = [n for n, _ in rest]
            mine = [x for x in some if x[1]["label"] == word]
            if many > 3 and many >= .5 * len(rest) and len({bisect_right(begins, n) for n, _ in mine}) >= .8 * many:
                out[(*k, word)], some = mine, [x for x in some if x[1]["label"] != word]
        out[k] = some
    return {k: v for k, v in out.items() if v}


def content(rows):
    """Keep linked titles (often headings themselves), not the navigation or a question box inside the results."""
    rows = [r for r in rows if r.get("at") and len(r["at"]) == 4 and real(r) and not r.get("hidden")]
    skip = [r["at"] for r in rows if r["role"] in ("Menu", "MenuBar", "Navigation") or r["label"].strip().casefold() == "people also ask"]
    return [r for r in rows if r["role"] not in ("MenuItem", "TabItem") and not any(pages.inside(r["at"], box) for box in skip)]


def lists(rows, here=""):
    """Every list of the page, in no order: groups of at least two things that look alike and stand like a list."""
    rows = content(rows)
    kinds = blocks(asides(owners(anchors(rows, here), rows)), rows)
    names = "\n".join({letters(r["label"]) for some in kinds.values() for _, r in some if r["label"]})
    starts = sorted((n, k) for k, some in kinds.items() for n, _ in some)
    # a heading says what the first list behind it is, unless it holds the name of one thing
    heads, owner = [n for n, r in enumerate(rows) if r.get("head") and real(r) and r["label"] and letters(r["label"]) not in names and not any(o["role"] == "Hyperlink" and o["label"] and letters(o["label"]) in letters(r["label"]) and pages.inside(o["at"], r["at"]) for o in rows[n + 1:n + 5])], {}
    for h in heads:
        r = rows[h]
        below = next((k for n, k in starts if n > h and rows[n]["at"][0] < r["at"][0] + 900 and rows[n]["at"][2] > r["at"][0] - 10 and not nameless(rows[n]["label"])), None)
        owner[h] = below
    times = Counter(rows[h]["label"] for h in heads)
    heads = [h for h in heads if times[rows[h]["label"]] < 4 and not sponsored(rows[h]["label"])]           # what stands over every one of them is no title of a list
    out = []
    for kind, some in kinds.items():
        for run in (x for y in named_ones(some, rows) for x in runs(y)):
            named = {r["value"].split("#")[0] for _, r in run if not nameless(r["label"])} if kind[0] == "link" else ()
            run = [(n, r) for n, r in run if not (named and nameless(r["label"]) and r["value"].split("#")[0] in named)]          # "Read more", far below the name
            for part in cut_at_heads(run, rows, [h for h in heads if owner[h] == kind]):
                if kind[0] == "link" and len(part) > 2 and not flowing(part):
                    part = filled(part, [some_ for k, some_ in kinds.items() if k[0] == "link" and k != kind], rows)
                if len(part) > 1:
                    out.append(made(kind, part, rows, heads))
    return [g for g in out if g]


def made(kind, part, rows, heads):
    """The things of one list with all that is written on each."""
    ns = [n for n, _ in part]
    spots = [rows[a:b] for a, b in above(rows, cuts(rows, ns))]
    things = [Thing(r, n, " ".join(r["label"].split()), str(r.get("value") or "") if r["role"] == "Hyperlink" else "", rs) for (n, r), rs in zip(part, spots)]
    timed = sum(bool(re.fullmatch(AGE, t.title, re.I)) for t in things) > .6 * len(things)
    if timed or len({t.title for t in things}) < .6 * len(things):          # "Select", "Start lesson", "Book", "3 hours ago": the name stands beside it
        for t in things:
            name = max((r["label"] for r in t.rows if r["role"] in ("Text", "DataItem") and not nameless(r["label"]) and not DEEDS.fullmatch(r["label"])), key=lambda x: min(len(x), 60), default="")
            t.title = next((" ".join(r["label"].split()) for r in t.rows if r.get("head") and r["label"]), "") or " ".join(name.split()) or t.title
    adverts(things, rows)
    said = statistics.median(len(t.text) for t in things)
    while len(things) > 3 and said > 60 and (end := next((k for k in (0, -1) if len(things[k].text) < min(40, .25 * said) and len(things[k].title) < 16), None)) is not None:       # a tab right over them, or the way to more below them
        things.pop(end)
    things = seen_order(things)
    g = Group(things, left=min(r["at"][0] for _, r in part), right=max(r["at"][2] for _, r in part))
    g.head = heading(rows, ns[0], heads, g)
    g.heads = columns(rows, ns[0], g)
    g.weight = weigh(kind, g)
    return g


def rtl(rows):
    """Respect a declared direction; otherwise use the first strong letter of each name."""
    votes = Counter()
    for r in rows:
        if r.get("dir") in ("rtl", "ltr"):
            return r["dir"] == "rtl"
        for c in r["label"]:
            if (direction := unicodedata.bidirectional(c)) in ("R", "AL", "L"):
                votes[direction] += 1
                break
    return votes["R"] + votes["AL"] > votes["L"]


def seen_order(things):
    """As it stands on the page, line by line: what a page writes first is not always what stands first on it."""
    out, line, tall = [], None, statistics.median(t.row["at"][3] - t.row["at"][1] for t in things)
    begins = lambda t: t.row.get("top") or (t.row["at"][1], t.row["at"][0])            # with its picture
    reverse = rtl(t.row for t in things)
    for t in sorted(things, key=begins):
        y, x = begins(t)
        line = y if line is None or y > line + max(6, .6 * tall) else line
        out.append((line, -x if reverse else x, t.n, t))
    return [t for *_, t in sorted(out, key=lambda x: x[:3])]


def adverts(things, rows):
    """Marks those that are paid for: by their address, or by the word that stands in their box, or else right over them."""
    for t in things:
        t.ad = bool(PAID.search(t.to) or EXCLUDED.match(t.title) or t.row.get("pinned"))
    first, last = max(0, min(t.n for t in things) - 40), max(t.n for t in things) + 40
    marks = [r for r in rows[first:last] if len(r["label"]) < 60 and (sponsored(r["label"]) or r["label"].strip().casefold() == "pinned")]
    boxes = [r["at"] for r in rows[first:last] if r["role"] in BOXES] if marks else []
    for r in marks:
        x, y = r["at"][0], middle(r)
        held = min(((b[3] - b[1], n) for b in boxes if pages.inside(r["at"], b) for some in [[n for n, t in enumerate(things) if pages.inside(t.row["at"], b)]] if len(some) == 1 for n in some), default=None)
        if held:
            things[held[1]].ad = True
            continue
        # The badge can be over the picture, well to the left of the title.
        aligned = [t for t in things if (top := t.row.get("top") or (t.row["at"][1], t.row["at"][0])) and -6 <= top[0] - r["at"][3] <= 28 and top[1] - 5 <= x < t.row["at"][2]]
        if len(aligned) == 1:
            aligned[0].ad = True
            continue
        off = lambda r: abs(middle(r) - y) + abs(r["at"][0] - x) / 2 + (0 if r["at"][1] >= y - 12 else 60) if r["at"][0] - 60 <= x <= r["at"][2] + 60 and abs(middle(r) - y) < 130 else 9999
        n = min(range(len(things)), key=lambda n: off(things[n].row))
        others = min((off(o) for o in rows[first:last] if o["role"] == "Hyperlink" and o.get("value") != things[n].to and not nameless(o["label"])), default=9999)
        if off(things[n].row) < min(9999, others):         # and not over another one, which is none of these
            things[n].ad = True


def sponsored(text):
    import trail
    return bool(trail.SPONSOR.fullmatch(text.strip(" \u00b7:.")))


BOXES = {"ListItem", "DataItem", "Group"}


def cuts(rows, ns):
    """[(from, to)] of the rows that belong to each. A line of a table or an entry of a list says so itself, and what follows it without a name of its own is its second line. Elsewhere results.py knows
    where one ends and the next begins."""
    import results
    held = []
    for k, n in enumerate(ns):
        before, after = ns[k - 1] if k else -1, ns[k + 1] if k + 1 < len(ns) else len(rows)
        holds = [m for m in range(n, max(before, n - 40), -1) if rows[m]["role"] in BOXES and pages.inside(rows[n]["at"], rows[m]["at"]) and (after == len(rows) or not pages.inside(rows[after]["at"], rows[m]["at"])) and (before < 0 or not pages.inside(rows[before]["at"], rows[m]["at"]))]
        held.append(min(holds, default=None))
    if len(ns) > 1 and all(m is not None for m in held):
        ends = [next((m for m in range(a + 1, len(rows)) if not pages.inside(rows[m]["at"], rows[a]["at"])), len(rows)) for a in held]
        if sum(e < b for e, b in zip(ends, held[1:])) < .7 * (len(held) - 1):
            return list(zip(held, ends))
        tall = statistics.median_high([b - a for a, b in zip(held, held[1:])])
        last, box = held[-1], rows[held[-1]]["at"]
        end = next((m for m in range(ends[-1], len(rows)) if m - last >= tall or rows[m]["at"][0] < box[0] - 8 or rows[m]["at"][2] > box[2] + 8 or rows[m]["at"][1] > box[3] + 60), len(rows))
        return list(zip(held, held[1:] + [end]))
    if len(ns) < 2:
        return [(max(0, ns[0] - 3), min(len(rows), ns[0] + 12))]
    heads = [n for n in range(max(0, ns[0] - 12), ns[-1]) if rows[n].get("head") and rows[n]["label"] and not any(rows[m].get("head") and rows[m]["label"] == rows[n]["label"] for m in range(max(0, n - 2), n))]
    begins = [next((h for h in reversed(heads) if (ns[k - 1] if k else -1) < h < n), None) for k, n in enumerate(ns)]
    if len(ns) > 2 and None not in begins and all(sum(a < h < b for h in heads) == 1 for a, b in zip(ns, ns[1:])) and any(rows[n]["role"] != "Hyperlink" or DEEDS.fullmatch(rows[n]["label"] or "-") for n in ns):       # a heading, and the button somewhere below it
        usual = statistics.median_high([b - a for a, b in zip(begins, begins[1:])])
        return list(zip(begins, begins[1:] + [min(len(rows), begins[-1] + usual)]))
    out, a = [], 0
    for some, title, _ in results.cut_up(rows, ns):
        if not some:
            out.append((ns[len(out)], ns[len(out)] + 1))
            continue
        a = next(n for n in range(a, len(rows)) if rows[n] is some[0])
        out.append((a, a + len(some)))
        a += len(some)
    return out


def above(rows, parts):
    """Who wrote it and when can stand over each name: then the last lines of one thing are the first of the next. It shows at the end: all have such lines last, and only the last one has none."""
    if len(parts) < 4 or any(a[1] != b[0] for a, b in zip(parts, parts[1:])):
        return parts
    left = min(rows[a]["at"][0] for a, _ in parts)
    looks = lambda n: (rows[n]["role"], abs(rows[n]["at"][0] - left) < 8)
    tail = []
    while len(tail) < min(6, *(b - a - 1 for a, b in parts[:-1])) and len({looks(b - 1 - len(tail)) for _, b in parts[:-1]}) == 1:
        tail.insert(0, looks(parts[0][1] - 1 - len(tail)))
    k, (a, b) = len(tail), parts[-1]
    timed = lambda part: any(SPAN.search(rows[n]["label"]) or DAY.search(rows[n]["label"]) for n in range(part[1] - k, part[1]))
    if not k or sum(map(timed, parts[:-1])) < .7 * (len(parts) - 1) or any([looks(m) for m in range(n, n + k)] == tail for n in range(a, b - k + 1)):
        return parts
    first = parts[0][0]
    first -= k if first >= k and [looks(m) for m in range(first - k, first)] == tail else 0
    return [(first, parts[0][1] - k)] + [(a - k, b - k) for a, b in parts[1:-1]] + [(a - k, b)]


def heading(rows, first, heads, g):
    """The words over a list: the last heading before it, or a line of its own right over it, that stands over its things."""
    top = min(t.row["at"][1] for t in g.things)
    over = lambda r: r["at"][3] <= top + 6 and r["at"][0] < g.right and r["at"][2] > g.left - 60 and abs(r["at"][0] - g.left) < 260
    n = next((h for h in reversed(heads) if h < first and over(rows[h])), None)
    line = next((k for k in range(first - 1, max(-1, first - 8), -1) if rows[k]["role"] == "Text" and over(rows[k]) and 2 < len(rows[k]["label"]) < 40 and not nameless(rows[k]["label"]) and not sponsored(rows[k]["label"])), None)
    return rows[n]["label"] if n is not None and top - rows[n]["at"][3] < 400 else rows[line]["label"] if line is not None else ""


def columns(rows, first, g):
    """The names over the columns of a table: a line of short words right above its first thing."""
    begin = min((r["at"][1] for r in g.things[0].rows), default=0)
    above = [r for r in rows[max(0, first - 40):first] if r["role"] in ("Text", "Button", "Hyperlink", "DataItem") and r["label"] and len(r["label"]) < 24 and r["at"][3] <= begin + 14 and begin - r["at"][3] < 60]
    if not above:
        return {}
    y = middle(above[-1])
    line = {r["at"][0]: r for r in above if abs(middle(r) - y) < 8}
    return {x: (r["label"], r["at"][2]) for x, r in line.items()} if len(line) > 2 else {}


def weigh(kind, g):
    """Menus are short words close together, results are long names with something between them, and take most of the page."""
    some = g.things
    titles = [min(len(t.title), 80) for t in some]
    tops = sorted({round(middle(t.row) / 10) * 10 for t in some})
    gap = statistics.median([b - a for a, b in zip(tops, tops[1:])]) if len(tops) > 1 else 30
    said = statistics.median(min(len(t.text), 400) for t in some)
    alike = Counter(t.row["label"] or t.to for t in some).most_common(1)[0][1] > .4 * len(some) or sum(bool(DEEDS.fullmatch(t.row["label"] or "-")) for t in some) > .5 * len(some)
    if len(some) < 3 or sum(nameless(t.title) for t in some) > .4 * len(some):
        return 0
    if flowing([(t.n, t.row) for t in some]):
        return .02 * min(sum(titles), 1500)
    if len(tops) == 1 and statistics.mean(titles) < 30:                      # a bar of links
        return .1 * sum(titles)
    w = (statistics.mean(titles) * min(len(some), 25) + min(len(some), 12) * min(said, 160) * .5) * max(.3, min(1, statistics.mean(titles) / 26)) * (1.6 if gap >= 60 else 1 if gap >= 30 else .5)       # with what is written on them besides
    w *= 1 + min(g.right - g.left, 1000) / 1000
    g.headed = headed = sum(any(r.get("head") and letters(r["label"]) and letters(r["label"]) in letters(t.title) for r in t.rows) for t in some) > .7 * len(some)
    w *= 1.5 if headed else .3 + .7 * even([(t.row["at"][0], t.row["at"][1]) for t in some])[0]
    if MORE_LIKE.search(g.head):
        w *= .5
    if re.search(r"(?i)\b(?:comments?|replies|kommentare|commentaires|comentarios)\b", g.head):
        w *= .3
    g.alike = alike
    if statistics.median(t.row["at"][2] - t.row["at"][0] for t in some) < 40 and (statistics.median(len(t.row["label"]) for t in some) > 8 or sum(not t.row["label"] for t in some) > .5 * len(some)):          # icons: their names are not to be seen
        w *= .1
    if alike:                               # "Add to cart" on each of them is no name
        w *= .4 if len({t.title for t in some}) > .8 * len(some) else .1
    if kind[0] in ("Button", "script", "SplitButton", "TabItem", "MenuItem"):
        w *= .7
    return w


def crossed(a, b):
    """Do two lists go through each other: the names, and who made them?"""
    for menu, other in ((a, b), (b, a)):        # all of it stands between two of the menu beside it
        begins = sorted(t.n for t in menu.things)
        if len(other.things) > 2 and menu.right <= other.left and len({bisect_right(begins, t.n) for t in other.things}) == 1:
            return False
    return a.things[0].n < b.things[-1].n and b.things[0].n < a.things[-1].n and min(a.right, b.right) - max(a.left, b.left) > -300 and sum(a.things[0].n < t.n < a.things[-1].n for t in b.things) >= .5 * len(b.things)


def within(g, o):
    """Is this a list inside of the things of that other one: several files below each release?"""
    begins = sorted(t.n for t in o.things)
    held = Counter(bisect_right(begins, t.n) for t in g.things)
    return g.left > o.left - 20 and Counter(t.row["at"][0] for t in o.things).most_common(1)[0][1] > .6 * len(o.things) and 0 not in held and len(held) <= .5 * len(g.things) and (len(begins) not in held or len(held) > 1)


high = lambda g: statistics.median(t.row["at"][3] - t.row["at"][1] for t in g.things)


def leading(groups):
    """Of those that go through each other only the heaviest: the others are parts of its things."""
    out, held = [], [(g, {id(t.row) for t in g.things}) for g in groups]
    groups = [g for g, mine in held if not any(len(theirs) > len(mine) and o.weight >= .9 * g.weight and len(mine & theirs) > .7 * len(mine) for o, theirs in held if o is not g)]          # the same list with one more in it
    links = [g for g in groups if g.things[0].to]
    first = lambda a, b: a.things[0].to and a.right <= b.left + 8 and a.weight > .5 * b.weight and abs(len(a.things) - len(b.things)) <= .2 * len(b.things) and a.things[0].n < b.things[0].n and crossed(a, b)
    groups = [g for g in groups if not any(first(o, g) for o in links if o is not g)]          # in a table what stands first is the name, and not the longest words
    for g in sorted(groups, key=lambda g: -g.weight):
        if not g.things[0].to and any(crossed(g, o) and o.weight > .1 * g.weight for o in links):
            continue                            # the buttons on things that have a link of their own
        if any(o is not g and (o.headed or high(o) > 1.2 * high(g)) and o.weight > .3 * g.weight and within(g, o) for o in groups):
            continue                            # a list inside of one thing: the files of the first release
        if g.alike and any(not o.alike and o.weight > .1 * g.weight and crossed(g, o) for o in groups):
            continue                            # "More like this" on each of them, and their names are links as well
        if g.weight > 0 and not any(crossed(g, o) for o in out):
            out.append(g)
    return out


def known(rows, here):
    """On a few sites the address of a thing has a form that is known: then there is nothing to find out. Its rows in their order, without adverts. None anywhere else."""
    rule = next((item for site_, item in reflex.ITEMS if site_.search(here or "")), None)
    if not rule:
        return None
    if rule.pattern.startswith("youtube"):      # neither a short nor a mix is one of its videos
        import playit
        return [x.row for x in playit.things(rows, here) if not x.short]
    open_, found, advert = rule.search(here), {}, reflex.paid(rows)
    for r in rows:
        m = rule.search(r.get("value") or "") if r["role"] == "Hyperlink" and not advert(r) else None
        if m and not (open_ and m[1] == open_[1]):
            found.setdefault(m[1], r)
    return list(found.values())


def own(rows, here="", groups=None, bare=True):
    """The page's own list, without its adverts, or None: there is none, or two of one weight. bare: with False they are in it, marked."""
    if (sure := known(rows, here)) is not None:
        rows = [r for r in rows if r.get("at") and real(r)]
        at = {id(r): n for n, r in enumerate(rows)}
        part_ = sorted((at[id(r)], r) for r in sure if id(r) in at) if len(sure) > 1 else ()
        return made(("link", "known"), part_, rows, []) if len(part_) > 1 else None
    some = leading(lists(rows, here) if groups is None else groups)
    mine = same(here, here) if here else None
    leads = lambda g: g.things[0].to and same(g.things[0].to, here) != mine          # buttons, and links that only fold something out, have to be more than a few
    if not some or some[0].weight < (40 if leads(some[0]) else 120) or len(some) > 1 and some[1].weight > .72 * some[0].weight:
        return None
    g = some[0]
    if any(rival(o, g) for o in some[1:]):
        return None
    g = Group([t for t in g.things if not t.to or same(t.to, here) != mine] or g.things, g.head, g.weight, g.left, g.right, g.heads, alike=g.alike)         # the page that is open is not one of them
    return bare_of_adverts(g) if bare else g


def rival(o, g):
    """The heavier list begins only below this one, and this one is of the same kind: the top stories over all the others. Which of them he looks at is not certain."""
    long_ = lambda g: statistics.median(len(t.title) for t in g.things)
    lines = len({round(middle(t.row) / 8) for t in o.things})
    return lines > 2 and o.weight > .1 * g.weight and long_(o) >= .6 * long_(g) > 12 and max(t.row["at"][3] for t in o.things) <= min(t.row["at"][1] for t in g.things) + 8 and min(o.right, g.right) > max(o.left, g.left)


def bare_of_adverts(g):
    good = [t for t in g.things if not t.ad]
    return Group(good, g.head, g.weight, g.left, g.right, g.heads, alike=g.alike) if good else g


# ---- what is written on them ------------------------------------------------------------
UNITS = [(r"s|secs?|seconds?|sekunden?", 1 / 60), (r"m|mins?|minutes?|minuten?", 1), (r"h|hrs?|hours?|stunden?|std", 60), (r"d|days?|tag(?:en?)?", 1440), (r"w|wks?|weeks?|wochen?", 10080), (r"mo|mos|mths?|months?|monat(?:en?)?", 43200), (r"y|yrs?|years?|jahr(?:en?)?", 525600)]
SPAN = re.compile(r"(?i)(?<![\w.,$])(\d+|an?|one|vor \d+) ?(" + "|".join(u for u, _ in UNITS) + r")\b\.?(?P<ago> ago)?")
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
DAY = re.compile(r"(?i)\b(?P<y>20\d\d)[-/.](?P<m>\d\d?)[-/.](?P<d>\d\d?)\b|\b(?P<mon>" + "|".join(MONTHS) + r")\w*\.? (?P<d2>\d\d?)(?:st|nd|rd|th)?(?:,? (?P<y2>20\d\d))?\b|\b(?P<d3>\d\d?)\.? (?P<mon3>" + "|".join(MONTHS) + r")\w*\.?(?:,? (?P<y3>20\d\d))?\b")


def said(t):
    return [" ".join(r["label"].split()) for r in t.rows if r["label"].strip()]


def age(t, today=None):
    """How many minutes ago, by the first time that is written on it, or None."""
    import datetime
    lines = said(t)
    for ago in (True, False):               # "3 days ago" is surely a time, "3d" alone in a cell of its own is one, too, and "12 min read" is none
        for x in lines:
            for m in SPAN.finditer(x):
                if m["ago"] if ago else m[0].strip() == x.strip():
                    n = 1 if m[1].casefold() in ("a", "an", "one") else int(re.sub(r"\D", "", m[1]))
                    return n * next(k for u, k in UNITS if re.fullmatch(u, m[2], re.I))
    if any(re.search(r"(?i)\bjust now\b", x) for x in lines):
        return 0
    if any(re.search(r"(?i)\byesterday\b", x) for x in lines):
        return 1440
    today = today or datetime.date.today()
    for x in lines:
        if (len(t.rows) == 1 or x is not t.row["label"]) and (m := DAY.search(x)):
            try:
                if m["y"]:
                    day = datetime.date(int(m["y"]), int(m["m"]), int(m["d"]))
                else:
                    y = m["y2"] or m["y3"]
                    day = datetime.date(int(y or today.year), MONTHS.index((m["mon"] or m["mon3"]).casefold()[:3]) + 1, int(m["d2"] or m["d3"]))
                    if not y and day > today + datetime.timedelta(2):
                        day = day.replace(year=today.year - 1)
                return (today - day).days * 1440
            except ValueError:
                continue
    return None


AMOUNT = r"(\d[\d.,]*) ?([kKmMbB]|thousand|million|billion)?\+?"
NEAR = dict(views=r"(?:views?|viewers?|watching|plays?|streams|listens?|downloads?|installs?|aufrufe|vues|visualizaciones|reads?)", likes=r"(?:points?|likes?|upvotes?|votes?|stars?|reactions?)", talk=r"(?:comments?|replies|answers?|kommentare)",
            volume=r"(?:vol(?:ume)?|v|24h volume)", cap=r"(?:mc|m ?cap|market ?cap|fdv)", up=r"(?:24h|change|gain|today)")


def figure(text, unit=""):
    n = float(re.sub(r",(?=\d{3}(?!\d))|(?<=[1-9])\.(?=\d{3}(?!\d))|(?<=[1-9]\d)\.(?=\d{3}(?!\d))", "", text).replace(",", ".").rstrip(".") or 0)
    return n * {"k": 1e3, "t": 1e3, "m": 1e6, "b": 1e9}.get(unit[:1].casefold(), 1)


def counted(t, what, heads=None):
    """The number of its views, points, comments or trades: "1.2M views", "Vol $30K", or what stands in the column of that name."""
    word = NEAR[what]
    for x in said(t):
        if m := re.search(rf"(?i)(?<![\w.,]){AMOUNT} (?:\w+ )?{word}\b", x) or re.fullmatch(rf"(?i){word}:? \$?{AMOUNT}", x.strip()):
            return figure(m[1], m[2] or "")
        if m := re.search(rf"(?i)\b{word} count:? {AMOUNT}", x):
            return figure(m[1], m[2] or "")
    # "480K" and "plays" can be pieces of their own
    texts = [r for r in t.rows if r["role"] == "Text" and r["label"].strip()]
    for a, b in zip(texts, texts[1:]):
        if abs(middle(a) - middle(b)) < 8 and (m := re.fullmatch(rf"\$?{AMOUNT}", a["label"].strip()) if re.fullmatch(rf"(?i){word}", b["label"].strip()) else re.fullmatch(rf"\$?{AMOUNT}", b["label"].strip()) if re.fullmatch(rf"(?i){word}:?", a["label"].strip()) else None):
            return figure(m[1], m[2] or "")
    if (n := cell(t, word, heads)) is not None or what != "views":
        return n
    lone = [m for r in texts for m in [re.fullmatch(r"(\d[\d.,]*) ?([kKmM])", r["label"].strip())] if m]         # "28.1K" on its picture, and no other number like it
    return figure(lone[0][1], lone[0][2]) if len(lone) == 1 else None


VALUES = re.compile(r"[+-]?[$\u20ac\u00a3]?\d[\d.,]*(?: ?(?:[KMBT%]|(?:s|m|min|h|d|w|mo|y|secs?|mins?|hrs?|hours?|minutes?|days?|weeks?|months?|years?)(?: ago)?))?(?![\w.])", re.I)


def in_column(t, word, heads):
    """The words in the column of that name: by its place, or by the order where the whole line is one name, "BONK $0.57 1d $802K", under "Token Price Age Volume"."""
    names = [(x, label, end) for x, (label, end) in sorted((heads or {}).items())]
    k = next((k for k, (_, label, _) in enumerate(names) if re.fullmatch(rf"(?i)\W*(?:{word})\W*(?:\W*\d+ ?h)?\W*", label)), None)
    if k is None:
        return ""
    x, _, end = names[k]
    for r in t.rows:
        if r["role"] in ("Text", "DataItem", "Hyperlink") and r["label"].strip() and r["at"][2] - r["at"][0] < 2.5 * (end - x) + 80 and min(r["at"][2], end) - max(r["at"][0], x) > -6 and abs(r["at"][0] - x) < 60:
            return r["label"].strip()
    said = VALUES.findall(re.sub(r"(?<=\d),(?=\d{3})", "", t.row["label"]))
    numbers = [n for n, (_, label, _) in enumerate(names) if re.search(r"(?i)[a-z]", label)]
    after = len(names) - k
    return said[-after] if len(names) - 1 <= len(said) <= len(numbers) + 2 and after <= len(said) else ""


def cell(t, word, heads):
    """The number in the column of that name."""
    m = re.fullmatch(rf"([+-]?)[$\u20ac\u00a3]?{AMOUNT} ?%?", in_column(t, word, heads))
    return figure(m[2], m[3] or "") * (-1 if m[1] == "-" else 1) if m else None


def lasting(t):
    """How many seconds it goes on: "3:02", "1h 20m", "12 minutes"."""
    for r in t.rows:
        x = r["label"].strip()
        if m := re.fullmatch(r"(?:(\d+):)?(\d{1,2}):(\d\d)", x) or re.search(r"(?:^|[\s\u00b7|])(?:(\d+):)?(\d{1,2}):(\d\d)(?=$|[\s\u00b7|])(?! ?[ap]\.?m)", x):
            return int(m[1] or 0) * 3600 + int(m[2]) * 60 + int(m[3])
    for r in t.rows:
        if m := re.search(r"(?i)(?<!\w)(?:(\d+) ?h(?:rs?|ours?)?\.?,? ?)?(\d+) ?m(?:ins?|inutes?)?\b(?! ago)(?:,? (\d+) ?s(?:ecs?|econds?)?\b)?", r["label"]) or re.search(r"(?i)(?<!\w)(\d+) ?h(?:rs?|ours?)?\b()()(?! ago)", r["label"]):
            return int(m[1] or 0) * 3600 + int(m[2] or 0) * 60 + int(m[3] or 0)
    return None


def item(t):
    """Its price, stars and hours. Where all of it is written in the one link around it, that is what it says and not its name."""
    import results
    whole = letters(t.row["label"])
    if not any(r is not t.row and r["role"] in ("Text", "DataItem") and results.says(r["label"]) and letters(r["label"]) not in whole for r in t.rows) and results.says(t.row["label"]):
        text = " ".join(t.row["label"].split())
        i, now, takes, stars = results.read_card([dict(t.row, role="Text", value="")], None)[0], [p for p in results.prices(text) if p["kind"] == "now"], results.TAKES.search(text), results.rated(text)
        one = len({p["value"] for p in now}) == 1
        return replace(i, price=now[0]["value"] if one else None, money=now[0]["money"] if one else "", low=now[0]["value"] if one else None, sure=one, rating=stars[0], scale=stars[1], reviews=stars[2],
                       minutes=int(takes[1]) * 60 + int(takes[2] or 0) if takes else None, row=t.row, name=t.title, address=t.to)
    return replace(results.read_card(t.rows, t.row)[0], row=t.row, name=t.title, address=t.to)


def value(t, by, g):
    """What is written on it for this comparison, the best one the smallest. None: it does not say."""
    minus = lambda x: None if x is None else -x
    if by in ("new", "old"):
        a = age(t)
        if a is None and (x := in_column(t, r"age|created|updated|released|published|date|time", g.heads)):
            a = age(Thing(t.row, 0, rows=[dict(t.row, label=x)]))
        return a if by == "new" else minus(a)
    if by in ("views", "likes", "talk", "volume", "cap", "up"):
        return minus(counted(t, by, g.heads))
    if by in ("short", "long"):
        x = lasting(t)
        return x if by == "short" else minus(x)
    if by in ("price", "dear", "pay"):
        tiny = cell(t, r"price", g.heads)       # beside it stand its volume and what all of it is worth
        if tiny is not None:
            return tiny if by == "price" else -tiny
    i = item(t)
    if by in ("price", "dear", "pay"):
        if i.price is None or not i.sure or i.sold:
            return None
        return i.price if by == "price" else -(i.upto or i.price)
    return minus(i.stars) if by == "rating" else minus(i.reviews) if by == "reviews" else i.minutes


def best(g, by):
    """The one that comes first by this. Nothing to go by, two that are the same, or some that do not say it: then it is not certain."""
    shelf = lambda t: by in NEAR and sum(bool(re.search(rf"(?i)\d[\d.,]* ?[kmb]? {NEAR[by]}\b", x)) for x in {r["label"] for r in t.rows if r is not t.row}) > 2          # several others in the place of one
    some = [(value(t, by, g), t) for t in g.things if (len(t.rows) > 1 or t.row["label"]) and not shelf(t)]        # one that the page has not filled in yet says nothing at all
    said = [x for x in some if x[0] is not None]
    if by == "views" and len(said) < .7 * len(some):
        some = [(value(t, "likes", g), t) for t in g.things]
        said = [x for x in some if x[0] is not None]
    if len(said) < 2 or len(said) < .9 * len(some):
        raise Unsure("not all of them say that")
    if by in ("price", "dear", "pay") and len({item(t).money for _, t in said}) > 1:
        raise Unsure("the prices here are not all of one kind")
    first = min(x for x, _ in said)
    hits = [t for x, t in said if x == first]
    if len(hits) > 1 and by not in ("new", "old", "rating"):
        raise Unsure("two of them are the same there")
    return hits[0]


# ---- which one ----------------------------------------------------------------------------
def sided(groups, side):
    """The list at that side. The biggest one that begins there, when several stand below each other."""
    some = [g for g in leading(groups) if (lines := len({round(middle(t.row) / 8) for t in g.things})) > 2 or lines > 1 and len(g.things) > 3]          # a line of links along the foot of the page is no list at its left
    if len(some) < 2:
        raise Unsure("there are no two lists here")
    end = (min if side == "left" else max)(some, key=lambda g: (g.left if side == "left" else g.left))
    near = [g for g in some if abs(g.left - end.left) < 120]
    if len(near) == len(some):
        raise Unsure("the lists here do not stand beside each other")
    top = max(g.weight for g in near)
    near = [g for g in near if g.weight > .1 * top]
    if len(near) > 1:
        raise Unsure("several lists stand there")
    return near[0]


def under(groups, rows, name):
    """The list with that heading."""
    want = letters(name)
    hits = [g for g in groups if g.head and (letters(g.head) == want or len(want) > 3 and want in letters(g.head))]
    hits = leading(hits) or hits
    if not hits:                            # only bold words over it, and no heading to the page
        over = [r for r in rows if r["role"] == "Text" and real(r) and letters(r["label"]) == want]
        for r in over[:1]:
            for g in leading(groups):
                things = [t for t in g.things if t.row["at"][1] >= r["at"][3] - 4]
                if things and things[0].row["at"][1] - r["at"][3] < 150 and g.left < r["at"][2] and g.right > r["at"][0] and abs(g.left - r["at"][0]) < 120:
                    hits.append(Group(things, r["label"], g.weight, g.left, g.right, g.heads))
    if not hits:
        raise Unsure("no list is called that")
    if len(hits) > 1 and hits[1].weight > .72 * hits[0].weight:
        raise Unsure("two lists are called that")
    return hits[0]


class Caption(str):
    """An extra name on a result. On a dominant, regular list we can say which title will open."""


def doubts(rows, here, groups, g, n, named_=False):
    """What on the page speaks against this list, or against how it counts. To press the wrong thing costs him more than a moment of thinking."""
    some, first = g.things, g.things[:max(3, n + 1)]
    mine = {id(t.row) for t in some}
    held = {id(r) for t in some for r in t.rows}
    links = [r for r in rows if r["role"] == "Hyperlink" and r["label"] and r.get("at") and real(r) and not nameless(r["label"])]
    if len(some) < 4 or statistics.median(len(t.title) for t in some) < 6:
        yield "that is hardly a list"
    for o in groups if not named_ else ():      # another one that is nearly as much of the page, and no part of this one
        if o is not g and o.weight > .4 * g.weight and len({id(t.row) for t in o.things} & held) < .5 * len(o.things) and len(o.things) > 2:
            yield "two lists here are much alike"
    tall = lambda r: r["at"][3] - r["at"][1]
    for t in first:                             # its name is what is largest on it
        for r in t.rows:
            if r is t.row or r["role"] != "Hyperlink" or not r["label"] or nameless(r["label"]) or not real(r) or same(str(r.get("value")), here) == same(t.to or "", here):
                continue
            level = min(r["at"][3], t.row["at"][3]) - max(r["at"][1], t.row["at"][1]) > .5 * min(tall(r), tall(t.row))
            if not pages.inside(r["at"], t.row["at"]) and (tall(r) > 1.25 * tall(t.row) and len(r["label"]) > 3 or level and r["at"][0] < t.row["at"][0] and tall(r) >= .9 * tall(t.row)):
                yield Caption("something else on it could be its name")
    if not all(t.to for t in first):
        yield "they lead nowhere"
    wide = lambda r: r["at"][2] - r["at"][0]
    for t in first:                             # "owner / name", and a number in the corner of what has its name elsewhere
        a, whole = t.row["at"], next((r["at"] for r in rows if r["role"] in BOXES and pages.inside(t.row["at"], r["at"]) and sum(pages.inside(o.row["at"], r["at"]) for o in some) == 1 and wide(r) < 1400), t.row["at"])
        for r in links:
            b = r["at"]
            if id(r) in mine or same(str(r.get("value")), here) == same(t.to, here) or pages.inside(b, a) or pages.inside(a, b):
                continue
            level = min(a[3], b[3]) - max(a[1], b[1]) > .5 * min(a[3] - a[1], b[3] - b[1])
            if level and abs(tall(r) - tall(t.row)) <= 1 and 0 <= b[0] - a[2] < 28:
                yield Caption("two names stand side by side")
            if pages.inside(b, whole) and (b[1] < a[1] - 4 or level and b[2] <= a[0]) and len(r["label"]) > 1:
                yield Caption("another name stands before it")
        own_lines = {b[1] for r in t.rows for b in [r["at"]] if r["role"] == "Hyperlink" and r is not t.row and r["label"] and abs(tall(r) - tall(t.row)) <= 2 and 4 < b[0] - a[0] < 60 and b[1] > a[3] - 4}
        if len(own_lines) > 2:
            yield "each of them has a list of its own"
    heads = [r for r in rows if r.get("head") and r["label"] and r.get("at") and real(r) and begin_of(some) - 8 <= r["at"][1] <= max(t.row["at"][3] for t in some)]
    if len(heads) >= .7 * len(some) and sum(any(pages.inside(h["at"], t.row["at"]) or pages.inside(t.row["at"], h["at"]) for h in heads) for t in some) < .7 * len(some):
        yield Caption("their names stand in headings, and these are not")
    area = lambda r: wide(r) * tall(r)
    size, high = statistics.median(area(t.row) for t in some), first[0].row["at"][3]
    for r in rows:                              # the big story over or beside them
        if r["role"] != "Hyperlink" or id(r) in held or not r.get("at") or not real(r) or r["at"][1] > high or same(str(r.get("value")), here) in {same(t.to, here) for t in some}:
            continue
        if area(r) > max(2.5 * size, 60000) and r["at"][1] > begin_of(some) - 900:
            yield "something bigger stands before them"
    lefts = sorted({t.row["at"][0] for t in first})
    lines = len({round(middle(t.row) / 8) for t in first})
    if lines == len(first) and any(4 < b - a < 60 for a, b in zip(lefts, lefts[1:])):
        yield "some of them stand under others"
    tops = sorted({(t.row.get("top") or t.row["at"][1:])[0] for t in some})
    steps = [b - a for a, b in zip(tops, tops[1:]) if b - a > 12]
    usual = statistics.median(steps) if steps else 0
    end = (first[-1].row.get("top") or first[-1].row["at"][1:])[0]
    if usual and any(b - a > 2.2 * usual for a, b in zip(tops, tops[1:]) if a < end):
        yield "one of them could be missing"
    begin = min((t.row.get("top") or t.row["at"][1:])[0] for t in some)
    addresses = {same(t.to, here) for t in some if t.to}
    for r in links:                             # one that looks the same, before or between them, and is not counted
        if id(r) in mine or same(str(r.get("value")), here) in addresses or r["at"][1] > end + 4 or r["at"][1] < begin - 2.5 * max(usual, 40):
            continue
        if any(abs(r["at"][0] - t.row["at"][0]) <= 3 and abs(tall(r) - tall(t.row)) <= 2 for t in first) and not (id(r) in held and tall(r) < 14):
            yield Caption("something like them is not counted")


def begin_of(some):
    return min((t.row.get("top") or t.row["at"][1:])[0] for t in some)


def called_so(groups, page, noun):
    """A word for a thing that is not among the usual ones counts only where the page itself uses it: over its own list, over another one, or as its own name."""
    stem = letters(noun)[:-1] if len(noun) > 4 and noun.endswith(("s", "y")) else letters(noun)
    g = page and next((g for g in groups if g.things[0].row is page.things[0].row), page)
    if sum(stem in letters(o.head) and len(o.things) > 2 for o in groups) > 1 and not (g and stem in letters(g.head)):
        return None
    hits = [g] if g and (stem in letters(g.head) or sum(stem in letters(t.row["label"]) for t in g.things) > .5 * len(g.things)) else sorted((o for o in groups if stem in letters(o.head) and o.weight >= 40), key=lambda o: -o.weight)
    return hits[0] if hits else None


PAID = re.compile(r"(?i)://(?:ads?|adclick)\.|[?&](?:ad|sponsored|promoted)=(?:1|true)(?:[&#]|$)|/aclk\?|/sspa/")
EXCLUDED = re.compile(r"(?i)^(?:sponsored|promoted|advertisement|pinned|ad)(?:$|\s*[:|,\u00b7\u2022\u2014-]\s*)")


def cards(groups):
    """A repeated card has its own line of detail directly beneath the link. A row of menu links or the compact list in the margin does not."""
    for g in groups:
        if len(g.things) < 3 or g.alike or not all(t.to and not nameless(t.title) for t in g.things):
            continue
        first = g.things[0].row["at"]
        width = first[2] - first[0]
        if width < 100 or any(abs(t.row["at"][2] - t.row["at"][0] - width) > 3 for t in g.things):
            continue
        def detail(t):
            x, _, _, bottom = t.row["at"]
            return any(r["role"] == "Text" and len(r["label"]) >= 12 and abs(r["at"][0] - x) < 8 and 0 <= r["at"][1] - bottom < 24 for r in t.rows)
        if all(map(detail, g.things)):
            columns = {t.row["at"][0] for t in g.things}
            if len(columns) == 1 or len({t.row["at"][1] for t in g.things}) * len(columns) <= len(g.things) + len(columns) - 1:
                yield g


def below(things):
    """The next visible row in the same column, not the next tile to its right."""
    selected = [t for t in things if t.row.get("selected") or t.row.get("focused")]
    if len(selected) != 1:
        raise Unsure("which item do you mean below?")
    x, _, right, bottom = selected[0].row["at"]
    other = [t for t in things if t.row["at"][1] >= bottom and max(x, t.row["at"][0]) < min(right, t.row["at"][2])]
    if not other:
        raise Unsure("there is nothing below that one")
    return other[0]


class Either(Unsure):
    def __init__(self, a, b):
        super().__init__("two results fit")
        self.options = a, b


def alternatives(groups, n, top):
    """The requested place in each plausible list, never a menu or an action."""
    if not isinstance(n, int):
        return
    first = None
    for g in sorted(groups, key=lambda g: -g.weight):
        things = [t for t in g.things if not t.ad and (top is None or middle(t.row) >= top)]
        if not -len(things) <= n < len(things) or MORE_LIKE.search(g.head):
            continue
        t = things[n]
        if not t.to or nameless(t.title) or not harmless(t.row, True):
            continue
        if first is None:
            first = t
        elif t.title != first.title and t.to != first.to:
            raise Either(first, t)


def uncertain(rows, g, groups, n, named):
    """Don't count across a break or guess which card a loose badge belongs to."""
    if not named and MORE_LIKE.search(g.head) and any(o.left < g.left - 120 and not MORE_LIKE.search(o.head) and abs(begin_of(o.things) - begin_of(g.things)) < 60 for o in groups):
        return True                         # a long sidebar beside a short row of results
    prefix = g.things[:n + 1] if n >= 0 else g.things[n:]
    if any(t.ad or PAID.search(t.to) for t in prefix):
        return True
    for r in rows:
        if not r.get("at") or not real(r) or not r["label"] or len(r["label"]) > 60:
            continue
        label = r["label"].strip().casefold()
        if not (sponsored(label) or label in ("pinned", "people also ask")):
            continue
        x, y, right, bottom = r["at"]
        for t in prefix:
            top, left = t.row.get("top") or (t.row["at"][1], t.row["at"][0])
            if left < right + 8 and x < t.row["at"][2] and top - 36 <= bottom and y < t.row["at"][3]:
                return True
    return False


def choose(rows, here, n=None, by=None, side="", head="", noun="", title="", low=None, word="", top=None, announce=False):
    """The one thing he means, as a Thing. Raises Unsure where that is not certain."""
    groups = lists(rows, here)
    direct = not (side or head or noun or by)
    special = known(rows, here) is not None
    regular = list(cards(groups)) if direct and not special else []
    if len(regular) > 1:
        alternatives(regular, n, top)
        raise Unsure("more than one list of cards")
    if regular:
        g = regular[0]
    elif side:
        g = sided(groups, side)
    elif head:
        g = under(groups, rows, head)
    else:
        g = own(rows, here, groups)
        if noun and not (g and noun.rstrip("s") in f"{title} {here}".casefold()):
            g = called_so(groups, g, noun)
        if not g:
            if direct:
                alternatives(groups, n, top)
            raise Unsure("it is not certain which list is meant")
    g = bare_of_adverts(g)
    if any(t.ad for t in g.things):
        raise Unsure("I see only sponsored or pinned items")
    if low and not by and not (side or head) and (g.things[0].row.get("top") or g.things[0].row["at"][1:])[0] > low - 20 and not (len(word) > 3 and g.things[0].to and word.rstrip("s").replace("result", "search") in f"{g.head} {title} {here}".casefold()):
        other = called_so(groups, None, word) if len(word) > 3 and not noun else None
        if not other or not isinstance(n, int) or not -len(other.things) <= n < len(other.things) or other.things[0].row["at"][1] > low:
            raise Unsure("he does not see that list yet")
        g = bare_of_adverts(other)
    if top is not None and not by and middle(g.things[0].row) < top:
        g = replace(g, things=[t for t in g.things if middle(t.row) >= top])
        if not g.things:
            raise Unsure("that list is above the part in view")
    if n == "below":
        return below(g.things), g
    if not regular and not special:
        why = "I cannot tell which ones to count" if not by and uncertain(rows, g, groups, n, side or head or noun) else next(doubts(rows, here, groups, g, len(g.things) if by else n, bool(head or side)), None)
        if why:
            # A search feed may have tags, captions and author links next to every title.
            # Only an opener that can actually say the title may use this less certain match.
            if (announce and direct and len(g.things) >= 8 and not MORE_LIKE.search(g.head)
                    and isinstance(why, Caption)
                    and all(t.to and not nameless(t.title) for t in g.things)
                    and len({t.row["at"][0] for t in g.things}) <= len(g.things) // 3
                    and not any(o.weight >= .3 * g.weight for o in leading(groups) if o.things[0].row is not g.things[0].row)):
                g.announce = True
            else:
                if direct:
                    alternatives(groups, n, top)
                raise Unsure(why)
    if by:
        return best(g, by), g
    if not -len(g.things) <= n < len(g.things):
        raise Unsure("there are not that many")
    return g.things[n], g


def part(thing, name, rows):
    """What is called that on this one thing: the comments of the second one, the Save button of the red bike."""
    want = " ".join(words.clean(name))
    able = [r for r in thing.rows if r["role"] in reflex.PRESSABLE | {"CheckBox"} and reflex.usable(dict(r, web=True)) and r is not thing.row]
    say = lambda r: " ".join(words.clean(r["label"] or ""))
    for test in (lambda r: say(r) == want, lambda r: reflex.label(r) == want or reflex.lead(r) == want, lambda r: f" {want} " in f" {say(r)} ", lambda r: reflex.alike(want, say(r))):
        hits = [r for r in able if test(r)]
        if hits:
            places = {r.get("value") or r["id"] for r in hits}
            return hits[0] if len(places) == 1 else None
    return None


# ---- his words -------------------------------------------------------------------------------
ORDER = {**reflex.FIRSTS, "4th": 3, "5th": 4, "sixth": 5, "seventh": 6, "eighth": 7, "ninth": 8, "tenth": 9}
NOUN = (r"(?:one|video|vid|clip|film|movie|episode|stream|song|track|short|result|hit|link|post|tweet|thread|story|article|headline|item|product|listing|offer|deal|ad|job|flight|trip|hotel|stay|room|house|car|recipe|game|book|show|mail|email|e mail|"
        r"version|release|build|lesson|course|match|token|coin|pair|entry|option|card|question|answer|issue|topic|picture|event|repo|repository|category|categorie|project|playlist|album|pull request|merge request|work item|blog post|bug report)s?")
VERB = r"(?:open(?: up)?|click(?: on)?|press|tap(?: on)?|hit|play|watch|select|pick|choose|put on|start|show me|go to|take me to|bring up|pull up|listen to)"
FIRST = rf"(?:the |that )?(?:very )?(?P<n>{'|'.join(sorted(ORDER, key=len, reverse=True))})"
BY = [(by, re.compile(rf"(?:the |that )?(?:{rule})")) for by, rule in (
    ("new", rf"(?:newest|latest|most recent)(?: {NOUN})?"), ("old", rf"oldest(?: {NOUN})?"), ("price", rf"(?:cheapest|lowest priced|least expensive)(?: {NOUN})?"), ("dear", rf"(?:most expensive|priciest|dearest)(?: {NOUN})?"),
    ("views", rf"(?:most (?:watched|viewed|played|popular|listened to|streamed|seen|downloaded|installed)|top viewed)(?: {NOUN})?|{NOUN} with the most (?:views|plays|viewers|downloads|streams)"),
    ("likes", rf"(?:most (?:liked|upvoted|loved)|highest scoring)(?: {NOUN})?|{NOUN} with the most (?:likes|points|upvotes|votes|stars)"),
    ("talk", rf"most (?:commented|discussed|talked about|commented on)(?: {NOUN})?|{NOUN} with the most (?:comments|replies|answers)"),
    ("volume", rf"{NOUN} with the (?:most|highest|biggest) (?:volume|vol)"), ("cap", rf"{NOUN} with the (?:highest|biggest|most|largest) (?:market cap|mcap|cap|mc)"), ("up", rf"(?:top|biggest) gainer|{NOUN} (?:that is|that's) up the most"),
    ("short", rf"shortest(?: {NOUN})?"), ("long", rf"longest(?: {NOUN})?"), ("rating", rf"(?:(?:best|highest|top) rated|best reviewed)(?: {NOUN})?"), ("reviews", rf"most reviewed(?: {NOUN})?"),
    ("pay", rf"(?:best|highest) (?:paid|paying)(?: {NOUN})?"), ("time", rf"(?:quickest|fastest)(?: {NOUN})?"))]
SIDE = r"(?:(?:in|on|from|of|to) )?(?:the |my )?(?P<side>left|right)(?: hand)?(?: side)?(?: (?:list|column|bar|panel|sidebar|side ?bar|side))?"
HEAD = r"(?:under|below|in|from|of|on) (?:the |my )?(?P<head>[^\W_].*?)(?: (?:list|section|column|table|shelf|row))?"
WHICH = [re.compile(rf"(?:{VERB} )?(?P<what>.+?) {SIDE}"), re.compile(rf"(?:{VERB} )(?P<what>.+?) {HEAD}")]
OTHER = r"(?!(?:tab|window|file|folder|program|screen|monitor|desktop|message|chat|box|field|button|time|day|week|month|year|page|part|half|thing|line|paragraph|section|chapter|word|letter|sentence|row|column|side|place|person|key|step|settings?)s?$)[a-z]{3,}"
NTH = re.compile(rf"{FIRST}(?: (?:{NOUN}|(?P<noun>{OTHER})))?")
PART = re.compile(rf"{VERB} (?:the |my )?(?P<part>[a-z][\w ]*?)(?: (?P<kind>button|link|icon))? (?:of|on|for|from|under|below|next to|beside) (?P<of>(?:the |that ).+)")
NEXT_TO = re.compile(rf"(?:{VERB}) (?:the |my )?(?P<part>.+?) (?P<way>next to|beside|under|below|underneath|above|over|for|left of|right of|to the left of|to the right of|on) (?:the |my )?(?P<of>.+)")
TALK = re.compile(r"^(?:it|that|this|them|these|those) \||\| (?:me|us|you|now|later|free|good|real|sure|once|a (?:bit|while|moment|minute|second)|from|again|one more|\w+ more time|(?:this|that) \w+,? (?:it|i|we|he|she|they|my|because))\b")
COLOUR = re.compile(rf"(?:{VERB}) (?:the |that )?(?:big |small |little |large )?(?P<colour>red|green|blue|orange|purple|yellow)(?: (?P<kind>button|link|one|icon|thing|circle|square))")
SHUT = re.compile(r"(?:close|dismiss|get rid of|shut|x out|clear|hide)(?: out(?: of)?)? (?:that|this|it|that thing|this thing|that box|this box|that window there)(?: (?:thing|box|message|notice|ad|bar|banner|strip))?|(?:make|get) (?:that|this|it)(?: thing)? (?:go away|out of (?:the|my) way)|x (?:that|this|it) out")
# "Show me" and "pull up" are an order only for one thing. With a span of time, several things or something that is written on it, he asks what is there
LOOKS = re.compile(r"(?:show me|pull up|bring up)\b")
PRESSES = re.compile(r"(?:click|press|tap|hit|select|pick|choose)\b")
TIME = (r"(?:(?:the )?rest of )?(?:(?:the|this|next|last|past|coming|every|all) )*(?:day|week|weekend|month|quarter|year|morning|afternoon|evening|night|today|tonight|tomorrow|yesterday|(?:mon|tues|wednes|thurs|fri|satur|sun)day|"
        r"january|february|march|april|june|july|august|september|october|november|december)s?")
SPAN_OF = re.compile(rf"{TIME}(?: (?:of|after|from|starting|to|until) .+)?")
WRITTEN = (r"(?:sender|date|amount|price|cost|total|sum|subject|author|address|phone number|status|size|deadline|rating|score|length|duration|time|name|title)s?")
SEVERAL = re.compile(rf"(?:the |that )?(?:{'|'.join(k for k in ORDER)}|newest|latest|most recent|oldest|cheapest|(?:most|least|best|highest|top) [a-z]+) (?:(?:two|three|four|five|six|ten|\d+|few)\b.*|(?!.* with the ){NOUN.removesuffix('s?')}s)(?: .*)?")
UNNAMED = re.compile(r"(?:a|an|some|something|anything|this|these|those|me|top (?:two|three|four|five|ten|\d+))\b|.*\b(?:bookmark\w*|i)\b")
WIDE = re.compile(r"\b(?:across|pages|(?:every|each|next|other) (?:page|site|tab)|sites|compared?)\b")          # more than what this page shows
# How it is to be opened is no name of a list
HOW = re.compile(r"(?P<rest>.+?),? (?:(?P<tab>(?:in|into) (?:a |an |its )?(?:new|separate|another|own|different|fresh) tab)|(?P<window>(?:in|into) (?:a |an |its )?(?:new|separate|another|own|different|private|incognito) window))?(?: ?(?P<behind>in the background))?")


def asks(said):
    """Is it about what is written there, about several things or about a span of time? That is for the model, and nothing is pressed to find it out."""
    bare = re.sub(rf"^{VERB} ", "", said)
    if SEVERAL.fullmatch(bare) or WIDE.search(bare):
        return True
    if LOOKS.match(said):
        return bool(re.search(rf"\b(?:{TIME}|{WRITTEN})\b", bare)) or bool(PART.fullmatch(said) or NEXT_TO.fullmatch(said))
    return False


KIND = dict(button={"Button", "SplitButton"}, link={"Hyperlink"}, icon={"Button", "SplitButton", "Hyperlink", "Icon"})
PLAYS = re.compile(r"(?:play|watch|put on|listen to)\b")


def meant(said):
    """His words as a step: {"n": 1, "side": "left"}, {"by": "views"}, {"part": "comments", "n": 1}, {"part": "save", "way": "next to", "of": "red bike"}, {"colour": "blue"}, {"shut": True}. None if they are about something else.
    said: as reflex.plain gives it."""
    if not said or len(said) > 160:
        return None
    if SHUT.fullmatch(said):
        return dict(shut=True)
    if m := COLOUR.fullmatch(said):
        return dict(colour=m["colour"], **({"kind": m["kind"]} if m["kind"] in KIND else {}))
    if (m := HOW.fullmatch(said)) and (m["tab"] or m["window"] or m["behind"]):
        step = meant(m["rest"]) if not m["window"] else None          # a window of its own is for the model
        return dict(step, how="behind" if m["behind"] else "tab") if step and not step.keys() & {"shut", "colour", "how"} and not PLAYS.match(said) else None
    if asks(said):
        return None
    if got := thing(said):
        return got
    for rule in WHICH:
        if (m := rule.fullmatch(said)) and (got := thing(m["what"])):
            g = m.groupdict()
            if re.match(r"an? ", g.get("head") or ""):         # no list is called "a ..."
                return None
            return dict(got, **({"side": g["side"]} if g.get("side") else {"head": g["head"]}))
    if (m := PART.fullmatch(said)) and (got := thing(m["of"])) and not thing(m["part"]):
        return dict(got, part=m["part"], **({"kind": m["kind"]} if m["kind"] else {}))
    if m := NEXT_TO.fullmatch(said):
        if m["way"] == "on" and not re.search(r" (?:button|link|icon)$", m["part"]):
            return None
        if len(m["part"].split()) > 5 or TALK.search(f'{m["part"]} | {m["of"]}'):
            return None                         # "hit it over one more time", "hit subscribe for me, my hands are full", "hit like on this video, it saved my day": no name of anything on the page
        if m["way"] == "for" and (not PRESSES.match(said) or SPAN_OF.fullmatch(m["of"]) or re.search(r"\band\b", said) or UNNAMED.match(m["part"])):
            return None                         # "click Edit for Leo" is a button beside him. "Open the pull request for the login fix" is a thing called so, and "my calendar for next week" no button at all
        part, kind = m["part"], ""
        if k := re.search(r"(?:^| )(button|link|icon)$", part):
            part, kind = part[:k.start()], k[1]
        return dict(part=part, way=m["way"].removeprefix("to the "), of=m["of"], **({"kind": kind} if kind else {}))
    return None


def thing(words_):
    """ "the second one", "open the newest video", or None."""
    said = re.sub(rf"^{VERB} ", "", words_)
    if said in ("the last one", "last one", "the last result", "the last item"):
        return dict(n=-1)
    if said in ("the one below", "the one below it", "the one underneath"):
        return dict(n="below")
    if m := re.fullmatch(r"(?:the )?number (\w{1,12})", said):
        import course
        if (number := course.number(m[1])) and 0 < number <= 99:
            return dict(n=number - 1)
        return None
    if m := NTH.fullmatch(said):
        if " " not in said.removeprefix("the ") and (m["n"] == "top" or said == words_):
            return None                         # "top" is a place as well, and "second" alone is nothing
        return dict(n=ORDER[m["n"]], word=said.rpartition(" ")[2], **({"noun": noun} if (noun := (m["noun"] or "")) else {}))
    for by, rule in BY:
        if rule.fullmatch(said):
            return dict(by=by)
    return None


# ---- beside, under, for ----------------------------------------------------------------------
def named(rows, name):
    """Where that stands on the page: the rows called so, or else those that have it in them."""
    want = " ".join(words.clean(name))
    for w in dict.fromkeys((want, re.sub(r" (?:button|link|icon|box|field|text|word|heading|picture|post|video|one)$", "", want))):
        for test in (lambda x: x == w, lambda x: len(w) > 2 and f" {w} " in f" {x} "):
            hits = [r for r in rows if r["label"] and real(r) and test(" ".join(words.clean(r["label"])))]
            if hits:
                return [r for r in hits if not any(o is not r and pages.inside(o["at"], r["at"]) and o["at"] != r["at"] for o in hits)] or hits
    return []


def called(rows, name, kind):
    """The controls of that name, or of that kind if he gave no name."""
    want = " ".join(words.clean(name))
    able = [r for r in rows if r["role"] in reflex.PRESSABLE | {"CheckBox", "Icon"} and r.get("enabled") is not False and real(r) and (not kind or r["role"] in KIND[kind])]
    if not want or want in ("it", "one"):
        return able if kind else []
    say = lambda r: " ".join(words.clean(r["label"] or ""))
    exact = [r for r in able if say(r) == want or reflex.label(r) == want]
    in_it = [r for r in able if f" {want} " in f" {say(r)} "]
    return exact + [r for r in in_it if not tally(r) and not any(r is x for x in exact)] if exact and all(map(tally, exact)) else exact or in_it or [r for r in able if reflex.alike(want, say(r))]


def tally(r):
    """ "star 30,997" leads to those who starred it, where there is a star to press as well."""
    return bool(re.search(r"\d", r["label"] or ""))


def beside(rows, here, part_, way, of, kind=""):
    """The one control he means by what stands next to it, above it, or by whose it is. The card or the line of a list that both stand in decides first, and then the places."""
    if not kind and re.fullmatch(NOUN, part_) and not any(" ".join(words.clean(r["label"] or "")) == part_ for r in rows):          # the video next to that one
        marks = named(rows, of)
        for g in leading(lists(rows, here)):
            if hits := [t.row for t in g.things if any(r is t.row or pages.inside(r["at"], t.row["at"]) for r in marks)]:
                return stands_by((), here, hits, [t.row for t in g.things if not any(t.row is r for r in hits)], "", way)
    marks, could = named(rows, of), called(rows, part_, kind)
    if kind == "button":                    # a link can be drawn as one
        try:
            return beside_(rows, here, marks, [r for r in could if not any(r is m for m in marks)], part_, way)
        except Unsure:
            could = called(rows, part_, "") if part_ else [r for r in rows if r["role"] == "Hyperlink" and r["label"]]
    return beside_(rows, here, marks, [r for r in could if not any(r is m for m in marks)], part_, way)


def beside_(rows, here, marks, could, part_, way):
    if not marks or not could:
        raise Unsure("nothing here is called that")
    spots, piles = [], []
    for m in marks:                         # the link and the words in it are one
        i = next((i for i, a in enumerate(spots) if near(a, m["at"])), None)
        spots.append(m["at"]) if i is None else None
        piles.append([m]) if i is None else piles[i].append(m)
    found = []
    for pile in piles[:12]:
        try:
            found.append(stands_by(rows, here, pile, could, part_, way))
        except Unsure:
            pass
    if len({r.get("value") or r["id"] for r in found}) != 1:
        raise Unsure("that stands here more than once" if found else "nothing of that name stands there")
    return found[0]


def stands_by(rows, here, marks, could, part_, way):
    if way in ("under", "below", "underneath", "for", "next to", "beside", "on"):
        for g in leading(lists(rows, here)):
            t = next((t for t in g.things if any(r is m for r in t.rows for m in marks) and not all(r["role"] in BOXES for r in marks)), None)
            inside_ = [r for r in could if t and any(r is x for x in t.rows)]
            inside_ = [r for r in inside_ if not tally(r)] or inside_
            if t and inside_ and len(g.things) > 2 and (part_ or len(inside_) == 1):
                if len({r.get("value") or r["id"] for r in inside_}) == 1:
                    return inside_[0]
    m = marks[0]["at"]
    level = lambda b: min(m[3], b[3]) - max(m[1], b[1]) > .4 * min(m[3] - m[1], b[3] - b[1])
    stands = lambda b: min(m[2], b[2]) - max(m[0], b[0]) > 0 or abs(m[0] - b[0]) < 40
    gap = {"left of": lambda b: level(b) and m[0] - b[2], "right of": lambda b: level(b) and b[0] - m[2], "above": lambda b: stands(b) and m[1] - b[3], "over": lambda b: stands(b) and m[1] - b[3]}
    down = lambda b: stands(b) and b[1] - m[3]
    aside = lambda b: level(b) and max(m[0] - b[2], b[0] - m[2])
    far = gap.get(way, down if way in ("under", "below", "underneath") else aside)
    some = sorted(((d, (r["at"][0] if way in ("under", "below", "underneath", "above", "over") else 0), n) for n, r in enumerate(could) if (d := far(r["at"])) is not False and d >= -6), key=lambda x: x)
    if not some or some[0][0] > 700:
        raise Unsure("nothing of that name stands there")
    first = could[some[0][2]]
    if len(some) > 1 and way in ("next to", "beside", "for", "on") and some[1][0] < some[0][0] + 12 and (could[some[1][2]].get("value") or could[some[1][2]]["id"]) != (first.get("value") or first["id"]):
        raise Unsure("two of them stand as near")
    return first


def near(a, b):
    return pages.inside(a, b) or pages.inside(b, a) or abs(a[0] - b[0]) < 12 and abs(a[1] - b[1]) < 60


# ---- on the page ---------------------------------------------------------------------------------
def every(page):
    """All rows of the page, also those out of sight."""
    a = pages.client()
    return pages.rows_of(page.doc.FindAllBuildCache(4, a.kinds, a.wanted), pages.Known.of(page.at["window_id"]), True)


def written(page):
    """All that the page says apart from what is in lists other than its own, or nothing when there are no others to leave out."""
    rows = every(page)
    groups = lists(rows, page.url)
    if not (g := own(rows, page.url, groups)):
        return ""
    mine = {id(r) for t in g.things for r in t.rows}
    others = {id(r) for o in groups for t in o.things for r in t.rows} - mine
    said = [r["label"] for r in rows if id(r) not in others and r["label"]]
    return "\n".join(x for n, x in enumerate(said) if said[n - 1:n] != [x]) if others else ""


def shades(page, rows, colour):
    """How much of each of them has that colour, by the picture of the page: {id: 0 to 1}."""
    import cv2
    from react import React
    view, (left, top) = React.shot(page)
    out = {}
    for r in rows:
        l, t, x, b = r["at"]
        part_ = view[max(0, t - top):max(0, b - top), max(0, l - left):max(0, x - left)]
        out[r["id"]] = cv2.countNonZero(React.mask(part_, colour)) / (part_.shape[0] * part_.shape[1]) if part_.size else 0
    return out


def coloured(page, colour, kind=""):
    """The one control that is painted in that colour."""
    able = [r for r in page.body if r["role"] in reflex.PRESSABLE | {"CheckBox"} and r.get("enabled") is not False and real(r) and (not kind or r["role"] in KIND[kind] | {"Hyperlink"})]
    share = shades(page, able, colour)
    hits = [r for r in able if share[r["id"]] > .45 and not any(o is not r and share[o["id"]] > .45 and pages.inside(o["at"], r["at"]) and o["at"] != r["at"] for o in able)]
    size = lambda r: (r["at"][2] - r["at"][0]) * (r["at"][3] - r["at"][1])
    hits.sort(key=size, reverse=True)
    tall = sorted(hits, key=lambda r: r["at"][1] - r["at"][3])
    if len(hits) > 1 and size(hits[0]) > 3 * size(hits[1]):          # the little marks beside it are no buttons to him
        hits = hits[:1]
    elif len(tall) > 1 and tall[0]["at"][3] - tall[0]["at"][1] >= 1.4 * (tall[1]["at"][3] - tall[1]["at"][1]):
        hits = tall[:1]
    if len({r.get("value") or r["id"] for r in hits}) != 1:
        raise Unsure(f"{'several' if hits else 'none'} of the buttons here {'are' if hits else 'is'} {colour}")
    return hits[0]


GOES = re.compile(r"(?i)(?:close|dismiss|hide|minimi[sz]e)(?:(?: [\w-]+){0,2}? (?:message|notice|announcement|banner|bar|pop-?up|ad|dialog|modal|player|chat|box|tip|tour ?tip|notification|alert|promo|offer|window|for \d+ (?:days?|hours?)))?|got it|not now|no,? thanks|maybe later")


def closes(page):
    """What closes the thing that lies on top: a box over the page before a strip at its edge. Only what can be reached is asked about, so what lies under a box is out of it."""
    import overlay
    box, body = pages.box_of(page.doc), page.body
    if one := lone_cross(page, body):
        return one
    within = overlay.closer(body, box, page.url)
    crosses = [r for r in body if r["role"] in overlay.PRESS and overlay.CROSS.fullmatch(r["label"] or "")]
    free = [r for r in {r["id"]: r for r in within + crosses}.values() if r.get("enabled") is not False and reached(page, r)]
    covered = [r for r in body if r["role"] in overlay.PRESS and any(r is x for x in crosses) and not any(r is x for x in free)]
    rows = [r for r in body if not any(r is x for x in covered)]
    hits = [r for r in overlay.closer(rows, box, page.url) if any(r is x for x in free)] or [r for r in rows if r["role"] in overlay.PRESS and r.get("enabled") is not False and GOES.fullmatch(" ".join((r["label"] or "").split())) and reached(page, r)]
    if not hits:
        raise Unsure("nothing here has a button that closes it")
    also = [r for r in rows if r["role"] in overlay.PRESS and r.get("enabled") is not False and not any(r is h for h in hits) and (GOES.fullmatch(" ".join((r["label"] or "").split())) or overlay.CROSS.fullmatch(r["label"] or "")) and reached(page, r)]
    if len({r["at"] for r in hits + also}) > 1:             # a banner and a box, and he may mean either
        raise Unsure("several things here can be closed")
    return hits[0]


def lone_cross(page, body):
    """Most of the page lies under a box, and of what is free one small button at its top has no name: its cross."""
    import overlay
    able = [r for r in body if r["role"] in overlay.PRESS | {"Hyperlink"} and real(r) and r.get("enabled") is not False][:60]
    small = [r for r in able if r["role"] in overlay.PRESS and not r["label"] and max(r["at"][2] - r["at"][0], r["at"][3] - r["at"][1]) <= 60]
    if not small or len(able) < 6:
        return None
    free = [r for r in able if reached(page, r)]
    mine = [r for r in small if any(r is x for x in free)]
    if len(free) > .5 * len(able):
        return None
    if len(mine) != 1:
        raise Unsure("a box lies over the page, and none of its buttons is surely its cross")
    return mine[0]


def reached(page, r):
    """Does a press there arrive at it?"""
    try:
        x0, y0, x1, y1 = r["at"]
        return page.lands(r["at"], round((x0 + x1) / 2), round((y0 + y1) / 2)) is True
    except Exception:
        return True


# Every word on a control has to be one of these before it is pressed without the model: they show something, and change nothing. In the languages that TerpPilot is spoken to in. "Next" and "watch" are not
# here: on a form the one sends it, and on GitHub the other one subscribes.
SHOWS = set("""open view show see expand collapse unfold fold preview more less all details detail read learn play pause listen menu comments replies reviews notes files photos images videos history overview
    description info information about help faq chapters transcript lyrics answers filters filter options list grid map gallery page profile homepage website documentation docs changelog release results
    offnen ansehen anzeigen anschauen zeigen mehr weniger alle weiterlesen lesen erfahren ausklappen einklappen aufklappen zuklappen abspielen wiedergeben anhoren kommentare bewertungen bilder verlauf hilfe beschreibung ubersicht
    abrir ver mostrar mas menos todo todos todas leer saber detalles desplegar reproducir escuchar comentarios resenas opiniones fotos historial ayuda descripcion resumen
    ouvrir voir afficher plus moins tout tous toutes lire suite savoir deplier replier ecouter commentaires avis photos historique aide apercu
    apri vedi mostra visualizza espandi comprimi altro meno tutto tutti tutte leggi scopri dettagli riproduci ascolta commenti recensioni foto cronologia aiuto descrizione anteprima
    mais ler saiba detalhes expandir recolher reproduzir ouvir comentarios avaliacoes ajuda descricao historico""".split())
FILLS = set("the a of to in on for this these from der die das den dem im zu von el la los las de del en le les du des un une il lo gli i di o os as da do em".split())
STARTS = re.compile(r"(?:play|pause|abspielen|reproducir|reproduzir|riproduci) (?!.*\b(?:and|und|y|et|e|ed|to win|now)\b).+")


def harmless(row, own_name=False, closing=False):
    """Does a press on this only open, close, show or play something? own_name: it is a thing of the list, and what stands on it is its name."""
    import overlay
    import trail
    name = overlay.plain(re.sub(r"\d[\d.,]* ?[kKmM]?\b", " ", row["label"] or "")).strip()          # "1.2K comments"
    words_ = re.findall(r"[^\W\d_]+", name)
    if closing:
        return not words_ or bool(overlay.CROSS.fullmatch(row["label"]) or overlay.SHUT.fullmatch(name + " ") or GOES.fullmatch(" ".join(row["label"].split())))
    if row["role"] == "Hyperlink":
        to = str(row.get("value") or "")
        if not re.match(r"https?://", to) or trail.deeds(to):
            return False
        if own_name:
            return True
    elif row["role"] == "TabItem" or own_name and row["role"] in ("ListItem", "TreeItem", "DataItem"):
        return True
    elif row["role"] not in ("Button", "SplitButton", "MenuItem"):
        return False
    return bool(set(words_) & SHOWS) and not set(words_) - SHOWS - FILLS or bool(STARTS.fullmatch(name))


class Pagelist:
    DO = {"listed"}                             # not "pick": that opens file windows, see pickers.py
    PROOF = "pressed the matched row"
    PROMPT = ""                                 # it is for his words, not for the planner

    def __init__(self, host):
        self.host, self.outcome, self.named = host, "", False        # named: what was chosen is a thing of the list and carries its own name
        self.announce = ""

    def quick(self, said, window):
        if window is None or not hasattr(window, "tap") or str(window.app).casefold() not in reflex.BROWSERS:
            return None
        step = meant(said)
        if step and step.get("n") in (-1, "below"):
            # "From my bookmarks", or the first part of a longer job, is not the current list.
            if step.get("head") or not any(r["role"] == "Hyperlink" and r.get("label") for r in window.rows.values()):
                return None
        return dict(step, do="listed", **({"play": True} if PLAYS.match(said) else {})) if step else None

    def serve(self, step, page):
        self.outcome, self.announce = "", ""
        if page is None or not hasattr(page, "tap"):
            raise Trouble("there is no web page in front")
        me = self.host.terppilot
        page.steady()
        if not page.doc:
            raise Unsure("there is no page here")
        me.check()
        try:
            row = self.which(step, page)
        except Either as e:
            if step.get("part") or step.get("how") or step.get("play") or not pointing.local(self.host):
                raise
            pointing.page(self.host, page, ((t.row, t.title) for t in e.options))
            pointing.current(self.host).asking = "open", (0, 1)
            if session := getattr(self.host, "s", None):
                session.hush = True
            a, b = (words.shown(t.title)[:64] for t in e.options)
            raise small.Which(f"Which one: {a} or {b}?") from None
        except (pages.comtypes.COMError, ValueError, StopIteration):
            raise Unsure("the page changed while I read it") from None
        picked = isinstance(step, pointing.Pick)
        key, url = pointing.row_key(row), page.url
        def recheck(click):
            now = page.steady().rows.get(click["id"])
            expected = pointing.check(self.host, step, page) if picked else key
            if page.url != url or expected != pointing.row_key(now):
                raise Trouble("That result changed or is gone. Ask me for the list again.")
            return now
        self.press(page, row, bool(step.get("shut")), step.get("how") or "", recheck if picked or "n" in step else None)

    def which(self, step, page):
        self.named = False
        if isinstance(step, pointing.Pick):
            key = pointing.check(self.host, step, page)
            rows = [r for r in every(page) if pointing.row_key(r) == key]
            if len(rows) != 1:
                raise Trouble("That result changed or is gone. Ask me for the list again.")
            self.named = rows[0]["role"] == "Hyperlink" and bool(rows[0]["label"])
            return rows[0]
        if step.get("shut"):
            return closes(page)
        if step.get("colour"):
            return coloured(page, str(step["colour"]), step.get("kind") or "")
        if step.get("way"):
            return beside(every(page), page.url, step["part"], step["way"], step["of"], step.get("kind") or "")
        rows = every(page)
        _, top, _, bottom = pages.box_of(page.doc)
        announce = pointing.local(self.host) and not (step.get("part") or step.get("play"))
        hit, g = choose(rows, page.url, step.get("n"), step.get("by"), step.get("side") or "", step.get("head") or "", step.get("noun") or "", page.title, bottom, step.get("word") or "", top, announce)
        if step.get("part"):
            row = part(hit, step["part"], page.body)
            if not row:
                raise Unsure("it has nothing of that name")
            return row
        if step.get("n") == -1 and any(re.fullmatch(r"(?i)(?:load|show|see) more(?: results| items| posts)?", r["label"].strip()) for r in rows):
            if not pointing.local(self.host) or not harmless(hit.row, True):
                raise Unsure("there may be more items")
            self.announce = f"Opening {words.shown(hit.title)[:64]}, the last one loaded."
        elif g.announce:
            self.announce = f"Opening {words.shown(hit.title)[:64]}."
        pointing.page(self.host, page, ((t.row, t.title) for t in g.things), g.things.index(hit))
        self.named = not g.alike and (not hit.row["label"] or letters(hit.row["label"]) == letters(hit.title))
        return hit.row

    def press(self, page, row, closing=False, how="", recheck=None):
        """In view, still the same, and only what opens, closes, shows or plays something. All else, and all that would need his yes, is for the model, which knows what he asked for."""
        import surf
        me = self.host.terppilot
        if row["id"] not in page.rows or not inview(page, row):
            try:
                surf.seen(page, row)
            except Trouble:
                raise Unsure("the page does not show it") from None
            page.steady()
        now = page.rows.get(row["id"])
        if not now or now["label"] != row["label"] or str(now.get("value") or "") != str(row.get("value") or ""):
            raise Unsure("that moved")
        if not harmless(now, self.named, closing) or me.risk(dict(do="click", id=now["id"]), page):
            raise Unsure("that does more than show something")
        if recheck and self.announce:
            self.host.say(self.announce)
            me.check()
        if how:
            return self.beside(page, recheck(now) if recheck else now, how)
        me.act(dict(do="click", id=now["id"]), page, **({"before_press": recheck} if recheck else {}))
        self.outcome = f"Opened {words.shown(now['label'])[:80]}." if now["role"] == "Hyperlink" and now["label"] else f"Pressed {words.shown(now['label'])[:60]}." if now["label"] else "Pressed it."

    def beside(self, page, row, how):
        """In a tab of its own, as trail.py does it with several. "behind": and he stays where he is."""
        import sent
        import undo
        me, desk, was = self.host.terppilot, self.host.desktop, undo.spot(page)
        if row["role"] != "Hyperlink" or sent.veiled(page.at["window_id"]) or how == "behind" and not (was and was[1]):
            raise Unsure("that cannot be opened in a tab of its own from here")
        me.check()
        me.window = desk.go(str(row["value"]), False, None)          # without a window: always a new tab, also on the same site
        if how == "behind":
            me.window = desk.tab(None, was[1], page, stay=False)
        else:
            undo.went(me, desk, was)
        self.outcome = f"Opened {words.shown(row['label'])[:80] or 'it'} in a new tab{' in the background' * (how == 'behind')}."

    def around(self):
        return ""

    def told(self, step):
        return self.outcome.rstrip(".") or "Looking for it"

    def stop(self):
        pass                                    # it asks before every move whether he said stop

    def close(self):
        pass


def inview(page, row):
    l, t, r, b = pages.box_of(page.doc)
    return l <= (row["at"][0] + row["at"][2]) / 2 <= r and t <= (row["at"][1] + row["at"][3]) / 2 <= b
