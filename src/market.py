"""Read a public quote from the search just opened. Never send a page to a model or speak its prose."""
import re
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit

import privacy
import tongue


# Spoken name, search-card spellings. A bare dollar amount is not a CAD or AUD conversion.
CURRENCIES = {
    "usd": ("dollar", r"usd|(?:us |united states )?dollars?"),
    "eur": ("euro", r"eur|euros?"),
    "gbp": ("pound", r"gbp|(?:british )?pounds?(?: sterling)?"),
    "jpy": ("yen", r"jpy|(?:japanese )?yen"),
    "chf": ("franc", r"chf|(?:swiss )?francs?"),
    "inr": ("rupee", r"inr|(?:indian )?rupees?"),
}
NUMBER = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,15})(?:\.[0-9]{1,12})?"


def currency(word):
    return next((code for code, (_, names) in CURRENCIES.items() if re.fullmatch(names, word)), None)


def price(code, name):
    names = CURRENCIES[code][1]
    symbol = {"usd": r"\$", "eur": r"\u20ac", "gbp": r"\u00a3"}.get(code)
    if not symbol:
        return rf"(?P<{name}>{NUMBER})\s*(?:{names})"
    return rf"(?P<{name}_sign>{symbol})?\s*(?P<{name}>{NUMBER})(?({name}_sign)(?:\s*{code})?|\s*(?:{names}))"


def figure(query, rows):
    """Only complete equations or named price cards. Controls and links break adjacency.
    A rate for one, a second currency or an old result is not the amount requested."""
    pair = re.fullmatch(r"(?:(?:current|live|latest) )?(?:(\d+(?:\.\d+)?) )?([a-z]+) (?:to|in) ([a-z]+)(?: exchange rate)?(?: today| right now| now)?", query)
    if pair:
        source, target = currency(pair[2]), currency(pair[3])
        if not source or not target or source == target:
            return
        amount = Decimal(pair[1] or 1)
        pattern = rf"{price(source, 'amount')}\s*(?:=|equals?|is worth|is)\s*{price(target, 'value')}"
    else:
        asset = re.sub(r"^(?:(?:current|live|latest) )?(?:(?:price|value) of )?|(?: today| right now| now)$", "", query).removesuffix(" price")
        asset = asset.removesuffix(" stock").removesuffix(" share")
        if not asset:
            return
        target = "usd"
        pattern = (rf"(?:(?:market summary\s*>?|NASDAQ:|NYSE:|NYSEARCA:)\s*)?{re.escape(asset)}(?: stock)?(?: price)?\s*(?:is|:|=)?\s*"
                   + price(target, "value"))
    # Search widgets split the equation into text nodes, often one per line.
    # Require both edges to be row boundaries, not a number inside a snippet.
    text = "\n".join(" ".join(r["label"].split()) if r["role"] == "Text" else "|" for r in rows[:100])
    values = {}
    for hit in re.finditer(rf"^{pattern}\.?$", text, re.M | re.I):
        if pair and Decimal(hit["amount"].replace(",", "")) != amount:
            continue
        if re.match(r"\n(?:as of |yesterday|last (?:week|month|year)|historical|previous close)", text[hit.end():], re.I):
            continue
        value = Decimal(hit["value"].replace(",", ""))
        if value > 0:
            values[value] = hit["value"]
    if len(values) != 1:
        return
    value, digits = next(iter(values.items()))
    unit = CURRENCIES[target][0] + "s" * (value != 1 and target != "jpy") if tongue.code == "en" else target.upper()
    return f"{digits} {unit}, Google."


def results(url, terms):
    try:
        page = urlsplit(url)
    except ValueError:
        return False
    if page.scheme != "https" or page.netloc not in ("www.google.com", "google.com") or page.path != "/search":
        return False
    return [q.casefold() for q in parse_qs(page.query, keep_blank_values=True).get("q", ())] == [terms]


def opened(window, query, steps):
    """Both the action and the visible document must belong to this exact search."""
    if not window or len(steps) != 1 or steps[0]["do"] not in ("go", "set"):
        return
    terms = query.removeprefix("search the web for ").strip('"').casefold()
    step = steps[0]
    if not (results(step["url"], terms) if step["do"] == "go" else step["value"].casefold() == terms):
        return
    window.read()
    if window.asks or not results(window.url, terms) or privacy.names.hides(window.app, window.title, window.url):
        return
    if (answer := figure(terms, window.body)) and window.still_there():
        return answer
