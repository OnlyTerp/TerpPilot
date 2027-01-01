"""Literal chart commands. Every gesture uses the ordinary live step and approval path."""
import re
import time
from urllib.parse import parse_qs, urlsplit

import horizon
import markets
import webstate


STUDIES = {"rsi": "relative strength index", "macd": "moving average convergence divergence", "volume": "volume"}
NAMES = {name: key for key, title in STUDIES.items() for name in (key, title)}
STUDY = re.compile(rf"(add|put|throw|chuck|show|take|remove) (?:the )?({'|'.join(NAMES)})(?: indicator)?(?: (off|on|from|to)(?: (?:there|here|it|(?:the |this |my )?chart))?)?")
NUMBERS = dict(one=1, two=2, three=3, four=4, five=5, ten=10, fifteen=15, thirty=30)
INTERVAL = re.compile(rf"(?:put (?:this|it|the chart) on|go to|switch to|make (?:it|this)|(?:change|switch|set) (?:the |this )?(?:time ?frame|chart) to) (?:the |a )?([1-9][0-9]?|{'|'.join(NUMBERS)})[ -]?(minutes?|mins?|m|hours?|hrs?|h|days?|d)(?: chart| time ?frame)?")
SYMBOL = re.compile(rf"(?:change|switch|set) (?:the |this )?(chart|symbol) to ({markets.SYMBOL})")
TOOL = 'Indicators, metrics, and strategies'


def request(text):
    if len(text) > 160:
        return None
    said = re.sub(r"^(?:can you |could you |please )", "", " ".join(text.lower().split()).rstrip(".!?"))
    if m := STUDY.fullmatch(said):
        remove = m[1] in ("take", "remove")
        if not m[3] or remove == (m[3] in ("off", "from")):
            return ("remove" if remove else "add"), m[2]
    if m := INTERVAL.fullmatch(said):
        n, unit = NUMBERS.get(m[1], m[1]), m[2][0]
        return "interval", (str(n) + ("D" if unit == "d" else unit), f"{n} " + dict(m="minute", h="hour", d="day")[unit] + ("" if str(n) == "1" else "s"))
    if (m := SYMBOL.fullmatch(said)) and any(c.isalpha() for c in m[2]):
        # Chart also takes a look, type, scale or period. Only infer a ticker from a pair or exchange.
        if m[1] == "symbol" or ":" in m[2] or m[2].endswith(("usd", "usdc", "usdt", "btc", "eth", "sol")):
            return "symbol", m[2].upper()
    if re.fullmatch(r"(?:toggle|switch) (?:the )?log(?:arithmic)? scale", said):
        return "log", "alt+l"
    if re.fullmatch(r"(?:go |make (?:the |this )?chart )?full ?screen(?: (?:the |this )?chart)?", said):
        return "full", "shift+f"
    if m := re.fullmatch(r"(?:read(?: me)?|what's|what is|tell me) (?:the )?(open|high|low|close) (?:of|on|for) (?:this|the (?:displayed|selected)) (?:bar|candle)", said):
        return "candle", m[1]
    if re.fullmatch(r"(?:what(?:'s| is) (?:this|it) trading at|what(?:'s| is) (?:the |this )?(?:current )?price|read (?:me )?(?:the |this )?(?:price|level))(?: right now| now)?", said):
        return "quote", None
    if m := re.fullmatch(rf"{markets.OPEN}(?:the )?(holders|top traders)(?: tab)?", said):
        return "tab", m[1]


def one(rows):
    hits = iter(rows)
    first = next(hits, None)
    if next(hits, None) is None:
        return first


def chart(rows):
    return one(m.groups() for r in rows if r["role"] == "Image" and (m := markets.CHART_NAME.fullmatch(r["label"])))


def candle(rows, level):
    """Only a complete O/H/L/C strip on one line, not the title's last price."""
    def quotes():
        for i in range(len(rows) - 7):
            if rows[i]["label"] != "O":
                continue
            strip = rows[i:i + 8]
            if [r["label"] for r in strip[::2]] != list("OHLC"):
                continue
            if not all(r["role"] == "Text" and abs(r["at"][1] - strip[0]["at"][1]) <= 2 for r in strip):
                continue
            prices = [markets.amount(r["label"]) for r in strip[1::2]]
            if all(prices):
                yield prices["ohlc".index(level[0])]
    return one(quotes())


def builtin(rows, title):
    """A matching community script isn't the built-in, even if it has exactly the same title."""
    technicals = False
    for r in rows:
        if r["role"] == "Text" and r["label"].isupper():
            technicals = r["label"] == "TECHNICALS"
        elif technicals and r["role"] == "Button" and r["label"].lower() == title:
            yield r


def legends(rows, key):
    names = (key, STUDIES[key], "vol") if key == "volume" else (key, STUDIES[key])
    prefix = "More options for "
    for i, row in enumerate(rows):
        if row["role"] == "Button" and row["label"].startswith(prefix) and row["label"][len(prefix):].split(" · ")[0].lower() in names:
            yield i


def removal(rows, key):
    i = one(legends(rows, key))
    if i:  # no legend, or nothing in front of it: rows[-1] is not its button
        previous, anchor = rows[i - 1], rows[i]
        if previous["role"] == "Button" and previous["label"] == "Remove" and previous["at"][1::2] == anchor["at"][1::2]:
            return previous


def tab(rows, name):
    return one(r for r in rows if r["role"] in ("Button", "TabItem") and re.fullmatch(name + r"(?: \([0-9.,kmb]+\))?(?: collapse filters)?", r["label"].lower()))


def filters(rows, query):
    """Read back the site's actual bounds. Its age is inclusive; its liquidity cutoff is strict."""
    labels = {r["label"] for r in rows if r["role"] == "Button"}
    if not {"TOKEN", "PRICE", "AGE"} <= labels:
        return None
    bounds = []
    if "maxAge" in query:
        hours = int(query["maxAge"][0])
        alternatives = [f"Age: ≤{hours}h"]
        if hours % 24 == 0:
            alternatives.append(f"Age: ≤{hours // 24}d")
        if not (age := next((a for a in alternatives if a in labels), None)):
            return None
        bounds.append(age)
    if "minLiq" in query:
        liquidity = f"Liquidity: >${int(query['minLiq'][0]):,.2f}"
        if liquidity not in labels:
            return None
        bounds.append(liquidity)
    return ", ".join(bounds)


def opened(page, goal, url, check):
    """A visit alone isn't proof a market loaded, much less that it applied the filters."""
    if not hasattr(page, "steady") or markets.destination(goal) != url:
        return None
    wanted, deadline = urlsplit(url), time.monotonic() + 3
    query = parse_qs(wanted.query)
    while True:
        check()
        page.steady()
        live = urlsplit(page.url)
        if live.netloc == wanted.netloc and live.path.rstrip("/") == wanted.path.rstrip("/"):
            if (wall := webstate.of(page)) and wall.kind in ("human", "signin"):
                return "unproven", f"{wall.text} {wall.help}"
            if wall and wall.kind in webstate.BROKEN and not webstate.maybe(page, wall):
                return "fail", f"{wall.text} {wall.help}".strip()
            if "symbol" in query:
                if (now := chart(page.body)) and query["symbol"][0] in (now[0], now[0].split(":")[-1]):
                    return "done", f"Showing {now[0]}, {now[1]}."
            elif url.startswith(markets.DEX) and not markets.site(url):
                if (bounds := filters(page.body, query)) is not None:
                    return "done", "Showing DexScreener pairs" + (f". {bounds}." if bounds else ".")
            elif not wall and any(r["label"].casefold() in ("price", "liquidity", "price usd", "trending") for r in page.body):
                return "done", f"Opened {wanted.netloc.removeprefix('www.')}."
        if time.monotonic() >= deadline:
            return "unproven", "I opened the address but couldn't verify the market view."
        time.sleep(.15)


def applies(page, intent):
    where = markets.site(getattr(page, "url", ""))
    if intent[0] == "quote":
        return bool(where)
    if intent[0] == "tab":
        return bool(where and where != "tradingview")
    return where == "tradingview" and chart(page.body) is not None


def run(pilot, page, intent):
    what, value = intent
    url, bound = page.url, horizon.target(page)
    original = chart(page.body)
    single = lambda role, label: one(r for r in page.body if r["role"] == role and r["label"] == label)
    button = lambda label: single("Button", label)

    def click(row, **checks):
        pilot.act(dict(do="click", id=row["id"]), page, bound=bound, **checks)

    def until(read):
        end = time.monotonic() + 2.5
        while True:
            pilot.check()
            page.steady()
            if horizon.target(page)[:3] != bound[:3] or (what not in ("symbol", "tab") and page.url != url):
                return None
            if result := read():
                return result
            if time.monotonic() >= end:
                return None
            time.sleep(.09)

    def verify(check, message):
        return ("done", message) if until(check) else ("unproven", "I couldn't verify the change on the page.")

    if what in ("quote", "candle"):
        if horizon.target(page.steady()) != bound or chart(page.body) != original:
            return "unproven", "The chart changed before I could read the price."
        if what == "candle":
            if price := candle(page.body, value):
                return "answer", f"The displayed candle's {value} is {price}."
            return "unproven", "I couldn't verify one set of candle prices."
        title = next((t["label"] for t in page.tabs if t["selected"]), page.title)
        if price := markets.quote_on(url, title, page.body):
            of = price[0].split(":")[-1] if markets.site(url) == "tradingview" else "USD"
            return "answer", f"The page shows {of} at {price[1]}."
        return "unproven", "I couldn't identify one displayed price for this chart."
    if what == "tab":
        def active():
            p = urlsplit(page.url)
            r = tab(page.body, value)
            return r and (p.netloc, p.path) == (urlsplit(url).netloc, urlsplit(url).path) and (r.get("selected") or parse_qs(p.query).get("tab") == [value.split()[-1]])
        if not (row := tab(page.body, value)):
            return "unproven", f"I couldn't find one {value} tab on this pair."
        if not active():
            click(row)
        return verify(active, f"Showing {value}.")
    if what == "remove":
        key = NAMES[value]
        if not (row := removal(page.body, key)):
            return "unproven", f"I couldn't find a unique remove button for {value}."
        # Hover the legend title. Hovering an invisible button can move the crosshair instead.
        name = page.body[next(legends(page.body, key))]["label"].removeprefix("More options for ")
        label = single("Text", name)
        if label and row["at"][1] <= label["at"][1] < row["at"][3] and horizon.same_page(page, bound):
            pilot.check()
            left, top, right, bottom = label["at"]
            page.hover((left + right) // 2, (top + bottom) // 2)
        def same(step):
            current = removal(page.steady().body, key)
            return current and current["id"] == step["id"] == row["id"] and chart(page.body) == original
        click(row, pair_ready=same)
        return verify(lambda: chart(page.body) == original and button("Hide indicator legend") and next(legends(page.body, key), None) is None, f"Removed {value}.")
    if what == "add":
        key = NAMES[value]
        if next(legends(page.body, key), None) is not None:
            return "answer", f"{value} is already on the chart."
        if not (tool := button(TOOL)):
            return "unproven", "I can't see the indicator toolbar."
        click(tool)
        def search():
            return one(r for r in page.body if r["role"] == "Edit" and r.get("hint") == "indicators-dialog-search-input")
        if not (box := until(search)):
            return "unproven", "I couldn't find the indicator search field."
        pilot.act(dict(do="set", id=box["id"], value=value), page, bound=bound)
        if not (item := until(lambda: one(builtin(page.body, STUDIES[key])))):
            return "unproven", f"I couldn't identify the built-in {value}."
        click(item)
        seen = until(lambda: button("Join for free") or next(legends(page.body, key), None) is not None)
        if button("Join for free"):
            return "unproven", f"TradingView asks for an account to add {value}."
        if seen and chart(page.body) == original:
            if search() and (close := button("Close")):
                click(close)
            return "done", f"Added {value}."
        return "unproven", f"I couldn't verify {value} in the chart legend."
    if what == "interval":
        short, label = value
        if original[1] == label:
            return "answer", f"Already on {label}."
        if not (interval := button(original[1])):
            return "unproven", "I couldn't find the current interval."
        click(interval)
        if not (choice := until(lambda: single("Edit", "Interval") and button(short))):
            return "unproven", f"I couldn't find {label} in the interval menu."
        click(choice)
        return verify(lambda: chart(page.body) == (original[0], label), f"Switched to {label}.")
    if what == "symbol":
        if value in (original[0], original[0].split(":")[-1]):
            return "answer", f"Already on {value}."
        if not (picker := one(r for r in page.body if r.get("hint") == "header-toolbar-symbol-search")):
            return "unproven", "I couldn't find the symbol picker."
        click(picker)
        if not (box := until(lambda: single("Edit", "Symbol, ISIN, or CUSIP"))):
            return "unproven", "I couldn't find the symbol search field."
        pilot.act(dict(do="set", id=box["id"], value=value), page, bound=bound)
        def ready():
            field = single("Edit", box["label"])
            return (field and field["id"] == box["id"] and field["focused"] and field["value"] == value and
                    any(r["role"] == "Text" and r["label"] == value.split(":")[-1] for r in page.body))
        if not until(ready):
            return "unproven", "I couldn't verify the symbol search results."
        pilot.act(dict(do="key", keys="enter"), page, bound=bound, pair_ready=lambda step: ready() and box["el"].CurrentHasKeyboardFocus and page.value_of(box) == value)
        return verify(lambda: (now := chart(page.body)) and value in (now[0], now[0].split(":")[-1]), f"Showing {value}.")
    if not button(TOOL) or any(r["role"] == "Edit" and r["focused"] for r in page.body):
        return "unproven", "Show the chart toolbar and close the search box first."
    if what == "log" and button("Undo toggle log scale"):
        # A second toggle leaves the same button there, so nothing on the page could prove it.
        return "unproven", "The log scale was the last thing changed here, and I couldn't verify another switch, so I left it alone."
    pilot.act(dict(do="key", keys=value), page, bound=bound, pair_ready=lambda step: page.writes_in() is False and chart(page.body) == original)
    if what == "log":
        return verify(lambda: chart(page.body) == original and button("Undo toggle log scale"), "Toggled log scale.")
    return verify(lambda: chart(page.body) == original and not button(TOOL), "The chart is full screen.")
