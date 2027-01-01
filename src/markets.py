"""Public chart and pair pages. Only literal symbols, addresses and filters from the request."""
import re
from decimal import Decimal
from urllib.parse import quote, urlencode, urlsplit


CHART = "https://www.tradingview.com/chart/?symbol="
DEX = "https://dexscreener.com"
GECKO = "https://www.geckoterminal.com"
BIRD = "https://birdeyeterminal.com"
OPEN = r"(?:(?:open|pull up|bring up|load|go to|show(?: me)?|find)(?: the)? )?"
# "This chart" and "the live chart" name no symbol: one made of such a word would take him away from the chart he has.
NO_SYMBOL = frozenset("a an the this that these those my your our his her its it any another other same new old last next previous first current live full whole big main default blank empty saved "
                      "price stock crypto coin token market trading advanced basic candle candlestick line bar minute hour hourly day daily weekly monthly yearly".split())
SYMBOL = r"(?:[a-z][a-z0-9]{1,14}:)?[a-z0-9]{1,16}(?:\.[a-z])?"
AMOUNT = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,12})(?:\.[0-9]{1,18})?"
PAIRS = re.compile(rf"{OPEN}(new )?(solana )?pairs?"
                   r"(?: (?:under|less than|younger than|max age) (an?|one|[1-9][0-9]{0,2}) ?(hours?|hrs?|h|days?|d)(?: old)?)?"
                   r"(?: (?:with |and )?(?:at least|over|above|min(?:imum)?) \$?([1-9][0-9]{0,2}(?:,[0-9]{3})+|[1-9][0-9]{0,9}) ?([km]?) (?:liquidity|liq))?")
SITE = re.compile(r"\b(?:dex ?screener|gecko ?terminal|bird ?eye|trading ?view)\b", re.I)


def destination(text):
    if len(text) > 200 or not (site := SITE.search(text)):
        return None
    name = site[0].lower().replace(" ", "")
    request = re.sub(r"(?i)^(?:please |(?:can|could) you )", "", " ".join(text.split()).rstrip(".?!"))
    if m := re.fullmatch(rf"{OPEN}(?:the )?(?:solana )?(pair|pool|token) ((?-i:[1-9A-HJ-NP-Za-km-z]{{32,44}})) on {site[0]}", request, re.I):
        base = {"dexscreener": DEX + "/solana/", "geckoterminal": GECKO + "/solana/pools/", "birdeye": BIRD + "/solana/token/"}.get(name)
        if base and (name == "birdeye") == (m[1].lower() == "token"):
            return base + m[2]
        return None
    said = request.lower().replace(site[0].lower(), name)
    if name == "birdeye" and re.fullmatch(rf"{OPEN}birdeye on solana", said):
        return BIRD + "/solana"
    if " on " + name in said:
        said = said.replace(" on " + name, "", 1)
    elif re.match(rf"{OPEN}{name} ", said):
        said = said.replace(name + " ", "", 1)
    else:
        return None
    if (name == "tradingview" and (m := re.fullmatch(rf"{OPEN}({SYMBOL})( chart)?", said))
            and (m[2] or m[1].endswith(("usd", "usdt", "usdc", "btc")) or ":" in m[1]) and m[1] not in NO_SYMBOL and any(c.isalpha() for c in m[1])):
        return CHART + quote(m[1].upper())
    if name == "geckoterminal":
        if re.fullmatch(rf"{OPEN}new (?:pairs|pools)", said):
            return GECKO + "/explore/new-crypto-pools"
        if re.fullmatch(rf"{OPEN}solana (?:pairs|pools)", said):
            return GECKO + "/solana/pools"
    if name != "dexscreener" or not (m := PAIRS.fullmatch(said)) or not (m[1] or m[2]):
        return None
    url = DEX + ("/new-pairs" if m[1] else "") + ("/solana" if m[2] else "")
    filters = {}
    if m[3]:
        filters["maxAge"] = (int(m[3]) if m[3].isdigit() else 1) * (24 if m[4].startswith("d") else 1)
    if m[5]:
        filters["minLiq"] = int(m[5].replace(",", "")) * {"": 1, "k": 1000, "m": 1000000}[m[6]]
    return url + ("?" + urlencode(filters) if filters else "")


def site(url):
    """Only a chart or an individual token/pool. Never a screener or an embedded link in a query."""
    try:
        p = urlsplit(url)
    except ValueError:
        return None
    if p.scheme != "https":
        return None
    host = p.netloc.lower().removeprefix("www.")
    paths = {"tradingview.com": r"/chart/(?:[\w-]+/?)?", "dexscreener.com": r"/[\w-]+/[A-Za-z0-9]{24,90}/?",
             "geckoterminal.com": r"/[\w-]+/pools/[A-Za-z0-9]{24,90}/?", "birdeyeterminal.com": r"/[\w-]+/token/[A-Za-z0-9]{24,90}/?"}
    if host in paths and re.fullmatch(paths[host], p.path):
        return host.split(".")[0]


CHART_NAME = re.compile(rf"Chart for ({SYMBOL}), (.+)", re.I)
SUB = "₀₁₂₃₄₅₆₇₈₉"
TINY = re.compile(rf"0\.0([{SUB}]{{1,2}})([1-9][0-9]*)")


def amount(price):
    if tiny := TINY.fullmatch(price):
        n = int(tiny[1].translate(str.maketrans(SUB, "0123456789")))
        if not 1 <= n <= 17 or n + len(tiny[2]) > 24:
            return None
        return "0." + "0" * n + tiny[2]
    if re.fullmatch(AMOUNT, price) and Decimal(price.replace(",", "")) > 0:
        return price.replace(",", "")


def dollars(rows, i):
    """UIA may expose the subscript as a lower, smaller number, or also give the expanded price."""
    if i >= len(rows):
        return None
    if rows[i]["label"] == "$":
        i += 1
    elif not rows[i]["label"].startswith("$"):
        return None
    if i >= len(rows):
        return None
    first = rows[i]["label"].removeprefix("$")
    if first != "0.0":
        return amount(first)
    if i + 1 >= len(rows):
        return None
    sub = rows[i + 1]
    if sub["label"].startswith("$0."):
        return amount(sub["label"][1:])
    if i + 2 < len(rows) and re.fullmatch(r"[1-9]|1[0-7]", sub["label"]):
        last = rows[i + 2]
        x, y, right, bottom = rows[i]["at"]
        l, t, r, b = sub["at"]
        if (t > y and b > bottom and b - t < bottom - y and abs(right - l) <= 3 and abs(last["at"][0] - r) <= 3
                and abs(last["at"][1] - y) <= 2 and re.fullmatch(r"[1-9][0-9]*", last["label"])):
            return amount("0." + "0" * int(sub["label"]) + last["label"])


def quote_on(url, title, rows):
    """(instrument, exact displayed decimal string). No change %, order ticket, market cap or other pair."""
    where = site(url)
    if not where:
        return None
    if where == "tradingview":
        charts = [m[1] for r in rows if r["role"] == "Image" and (m := CHART_NAME.fullmatch(r["label"]))]
        if len(charts) == 1 and (m := re.match(rf"{re.escape(charts[0].split(':')[-1])}\s+({AMOUNT})(?:\s|$)", title, re.I)) and (price := amount(m[1])):
            return charts[0], price
        return None
    values = []
    for i, row in enumerate(rows):
        if row["role"] != "Text":
            continue
        if where == "geckoterminal":
            if not re.fullmatch(r".+ Price \([^)]+\)", row["label"]):
                continue
            start = i + (3 if i + 1 < len(rows) and rows[i + 1]["label"] == "by" else 1)
        elif row["label"].casefold() == "price usd":
            start = i + 1
        else:
            continue
        values.append(dollars(rows, start))
    if len(values) == 1 and values[0]:
        return urlsplit(url).path.rstrip("/").split("/")[-1], values[0]


WATCH = re.compile(rf"(?:please )?(?:watch (?:this|it|the price) and )?(?:ping me|tell me|alert me|notify me|let me know) "
                   rf"(?:when|if|once) (the price|this price|this|it|{SYMBOL}) "
                   r"(hits|reaches|passes|crosses|breaks|(?:goes|gets|breaks|drops|falls|moves|crosses|is) (?:under|below|over|above|past)) "
                   rf"\$?({AMOUNT})(?: dollars?)?", re.I)


def watch(text):
    m = WATCH.fullmatch(" ".join(text.split()).rstrip("?.!"))
    if not m or not (level := amount(m[3])):
        return None
    subject, action = m[1].lower(), m[2].lower()
    symbol = "" if subject in ("this", "it", "the price", "this price") else subject.upper()
    crossing = action in ("passes", "breaks", "goes past")
    if crossing or action in ("hits", "reaches", "crosses"):
        side = "hit"
    else:
        side = "below" if action.endswith(("below", "under")) else "above"
    rule = dict(symbol=symbol, level=level, side=side)
    if crossing:
        rule["crossing"] = True
    return dict(do="habit", act="watch", price=rule, what=f"{symbol or 'the price'} {action} {level}")


def bind(rule, price):
    value, level = Decimal(price[1]), Decimal(rule["level"])
    rule.update(instrument=price[0], rising=value < level)
    if rule.get("crossing") and value == level:
        rule["rising"] = None  # Starting on the level, a break can go either way.


def passed(price, rule):
    value, level = Decimal(price), Decimal(rule["level"])
    if rule["side"] == "hit":
        if rule["rising"] is None:
            return value != level
        return value >= level if rule["rising"] else value <= level
    return value > level if rule["side"] == "above" else value < level
