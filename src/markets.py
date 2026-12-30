"""Public chart and pair pages. Only literal symbols, addresses and filters from the request."""
import re
from urllib.parse import quote, urlencode


CHART = "https://www.tradingview.com/chart/?symbol="
DEX = "https://dexscreener.com"
GECKO = "https://www.geckoterminal.com"
BIRD = "https://birdeyeterminal.com"
OPEN = r"(?:(?:open|pull up|bring up|load|go to|show(?: me)?|find)(?: the)? )?"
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
    if m := re.fullmatch(rf"{OPEN}(?:the )?(?:solana )?(pair|pool|token) ([1-9A-HJ-NP-Za-km-z]{{32,44}}) on {site[0]}", request, re.I):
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
            and (m[2] or m[1].endswith(("usd", "usdt", "usdc", "btc")) or ":" in m[1]) and any(c.isalpha() for c in m[1])):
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
