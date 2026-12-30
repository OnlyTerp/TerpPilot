"""Facts that change with time: prices, rates, hours, scores, weather, versions, news. They are never answered from what a model remembers.

    kind(goal)               which of these his question hangs on, or nothing. Everything else goes its way as before, and nothing is added to it
    rule(goal, now)          what the brain is told along with such a question
    sourced(say, goal, texts)    does the answer rest on something that was read, or only on the model?
    lookup(goal)             what to search the web for when nobody here has read it: the thing itself, never his amounts or his sentence
    Pages                    what was read in this talk, with its time

It decides by his words and by what was read, never by what a model says about itself. A wrong guess here costs a search, not an invented number.
"""
import re
import time

import tradinghours

COINS = dict(bitcoin="bitcoins?|btc", ethereum="ethereum|ether|eth", solana="solana|sol", dogecoin="dogecoins?|doge", ripple="xrp|ripple", cardano="cardano", litecoin="litecoins?|ltc", BNB="bnb", chainlink="chainlink", polkadot="polkadot", pepe="pepe", bonk="bonk",
             **{"shiba inu": "shiba(?: inu)?"})
METALS = dict(gold="gold", silver="silver", platinum="platinum", palladium="palladium", **{"crude oil": "(?:crude )?oil|brent"}, copper="copper")
MONEY = dict(USD=r"dollars?|usd|bucks|\$", EUR="euros?|eur|\u20ac", GBP="(?:british )?pounds?|sterling|gbp|\u00a3", JPY="yen|jpy|\u00a5", CHF="(?:swiss )?francs?|chf", INR="rupees?|inr", CNY="yuan|renminbi|cny", KRW="korean won|krw", MXN="(?:mexican )?pesos?|mxn", CAD="canadian dollars?|cad",
             AUD="australian dollars?|aud", SEK="(?:swedish )?kron(?:a|or)|sek", PLN="zloty|z\u0142oty|pln", BRL="reais|brl", TRY="(?:turkish )?lira")
word = lambda names: re.compile(rf"(?i)(?<!\w)(?:{names})(?!\w)")
ASSETS = {k: word(v) for k, v in {**COINS, **METALS}.items()}
CASH = {k: word(v) if not re.search(r"[$\u20ac\u00a3\u00a5]", v) else re.compile(rf"(?i){v.rsplit('|', 1)[1]}|(?<!\w)(?:{v.rsplit('|', 1)[0]})(?!\w)") for k, v in MONEY.items()}
SHARE = re.compile(r"(?<![\w'-])(?:(?P<a>(?!(?:[Tt]he|[Mm]y|[Aa]n?|[Oo]f|[Tt]hese|[Tt]hose|[Hh]ow|[Mm]any|[Mm]uch|[Tt]his|[Tt]hat|[Ii]n|[Ii]s|\d+)\b)[A-Za-z][\w&.'-]*) (?:shares?|stocks?)|(?:shares?|stocks?) (?:of|in) (?P<b>[A-Za-z][\w&.'-]*))\b")
STRONG = re.compile(r"(?i)\b(?:how much (?:is|are) (?:an? (?:ounce|barrel|gram|kilo) of )?(?:gold|silver|platinum|palladium|copper|oil|crude oil|brent)|(?:ounces?|barrels?|grams?|kilos?) of|worth|costs?|prices?|priced|valued?|rate|trading at|(?:is|are|'s) (?:gold|silver|platinum|palladium|copper|oil|crude oil|brent) at|in (?:dollars|euros|pounds|yen))\b")
THIS = re.compile(r"(?i)\b(?:th(?:is|at|e) (?:coin|token|stock|share)|(?:coin|token|share)s?|crypto)\b")
VALUE = re.compile(r"(?i)\b(?:worth|cost|costs|price|priced|value|valued|rate|convert\w*|how (?:much|many)|trading at|(?:is|are|was) .+ at|get for|pay|buy|sell for|in (?:dollars|euros|pounds|yen)|market cap|up or down|up today|down today)\b|'s .+ at\b")
GIVEN = re.compile(r"(?i)\b(?:costs?|is|are|at|worth) (?:a |about |only )?(?:[$\u20ac\u00a3]\s?\d[\d.,]*|\d[\d.,]* (?:dollars?|euros?|pounds?|yen|cents?|bucks)\b)|\b(?:bought|sold|paid)\b.*\d")        # he says the price himself, or asks about what was
OVER = re.compile(r"(?i)\b(?:in (?:1[89]|20)\d\d|(?:first|back) then|originally|ever|all[- ]time|history|invent\w*|why|explain|mean|difference|how (?:do|does|did)|works?|yesterday|last (?:week|month|year))\b")
PAST = re.compile(r"(?i)\b(?:war|battle|first|18\d\d|19\d\d|20[01]\d)\b")
SOON = r"(?:right now|now|at the moment|currently|today|tonight|tomorrow|still|yet|this (?:morning|afternoon|evening|weekend|week)|on (?:mon|tues|wednes|thurs|fri|satur|sun)day)"
KINDS = [(k, re.compile(rf"(?i){v}")) for k, v in dict(
    open=rf"\b(?:exchange|market|store|shop|bank|post office|pharmacy|supermarket|museum|restaurant|library|mall|walmart|costco|target|ikea|b\u00f6rse|bourse|bolsa|borsa)s?\b.*\b(?:open|closed?|closes|shut|trading)\b.*\b{SOON}\b|\b(?:when|what time|how late|how long|until when)\b.*\b(?:exchange|market|store|shop|bank|post office|pharmacy|supermarket|museum|library|mall|walmart|costco|ikea)s?\b.*\b(?:open|opens|close|closes)\b",
    score=r"\b(?:what(?:'s| is) the score|who(?:'s| is) (?:winning|leading|ahead)|final score|who won\b.*\b(?:today|tonight|yesterday|last night|this week(?:end)?|games?|match|race|election|fight|cup|final|grand prix|title|tournament|league|series)|(?:league|current) (?:table|standings))\b",
    weather=rf"\b(?:raining|snowing|sunny|cloudy|windy|weather|forecast|humid)\b.*\b(?:{SOON}|in [a-z]+)\b|\b(?:will it|is it going to) (?:rain|snow)\b|\bhow (?:hot|cold|warm) is it\b.*\b(?:in|now|outside|today)\b",
    version=r"\b(?:newest|latest|current|most recent|last|next)\b.{0,40}\b(?:versions?|releases?|updates?|patch|drivers?|firmware)\b(?!.* (?:from|by)\b)",
    news=r"\b(?:latest|current|today's|newest|breaking) (?:news|headlines?|president|prime minister|chancellor|ceo|champions?|record holder|mayor|king|queen|pope|interest rate|inflation(?: rate)?)\b|\bwho(?:'s| is) (?:the |now the )?(?:ceo|president|prime minister|chancellor|head|mayor|owner|coach) of\b|\bwhat(?:'s| is) (?:happening|going on) in [a-z]+ (?:right now|today|now)\b",
).items()]
ASKS = re.compile(r"(?i)\?|\b(?:what|who|when|which|how|is|are|was|does|do|did|will|would|could|convert)\b")
ORDER = re.compile(r"(?i)^\W*(?:(?:hey|ok|okay|so|and|now|please|terp(?:pilot)?|(?:can|could|will|would) you)\W+)*(?:open|show|search|google|look|go|buy|sell|swap|send|pay|set|type|put|write|paste|add|make|create|draw|build|play|close|click|press|scroll|find|pull|bring|remind|ping|alert|notify|watch|wake|"
                   r"let me know|tell (?!me (?:what|who|when's|when is|how|if|whether)\b)|read|copy|save|mark|move|delete|book|order|remember|note)\b")
FIGURE = re.compile(r"(?<![\w.,])\d{1,3}(?:,\d{3})+(?:\.\d+)?(?!\d)|(?<![\d.,])\d+(?:\.\d+)*(?!\d)")
CLOCK = re.compile(r"(?i)(?<![\d.,])\d{1,2}(?::\d\d){1,2}(?:\s*[ap]\.?m\b\.?)?|(?<![\d.,$])\d{1,2}\s*[ap]\.?m\b\.?")
SPOKEN = re.compile(r"(?i)\b(\d+) (dollars?|euros?|pounds?|francs?) (\d\d)\b(?! (?:percent|times|of|each|shares?|coins?))(?![.,]?\d|%)")
AMOUNT = re.compile(rf"(?i)[$\u20ac\u00a3\u00a5]\s?(?:{FIGURE.pattern})|(?:{FIGURE.pattern})\s?(?:[$\u20ac\u00a3\u00a5]|(?:[a-z]+ ){{0,2}}(?:{'|'.join(v for v in MONEY.values()).replace(chr(92) + '$', 'usdt')})(?!\w))")
FILLER = {x.casefold() for x in "January February March April May June July August September October November December Jan Feb Mar Apr Jun Jul Aug Sep Oct Nov Dec Monday Tuesday Wednesday Thursday Friday Saturday Sunday Google Chrome Edge Firefox Search Eastern UTC The This That".split()}
UNKNOWN = re.compile(r"(?i)\b(?:(?:i|we) (?:do not|don['\u2019]?t|can['\u2019]?t|cannot|could not|couldn['\u2019]?t|am not able|have no)|not (?:shown|listed|on (?:this|the) (?:page|screen))|no (?:live|current|price)|need(?:s|ed)? (?:a |the |to |current |live ))\b")
GUESS = re.compile(r"(?i)\b(?:assum\w+|suppos\w+|let['\u2019]?s say|as an example|for example|hypothetical\w*|roughly speaking|last (?:i|time i) (?:knew|checked)|from memory|as far as i know|my (?:training|knowledge))\b")
NAME = re.compile(r"(?<!^)(?<![.!?] )\b[A-Z][\w'-]{2,}")
OLD, ROOM = 3600, 12_000                    # seconds after which a page read earlier says nothing about now; characters kept of one


def things(goal):
    """The things with a price he speaks of: [(name, what it is called)]."""
    out = [(name, rule) for name, rule in ASSETS.items() if rule.search(goal)]
    if m := SHARE.search(goal):
        name = m["a"] or m["b"]
        if not name.endswith(("'s", "\u2019s")) and name.casefold() not in ("the", "these", "those", "this", "some", "any", "more", "that", "stock", "market", "buy", "sell", "sold", "bought", "trade", "own", "hold", "have", "get", "many", "your", "our", "his", "her", "their"):
            out.append((name, word(re.escape(name))))
    return out


def monies(goal):
    return [k for k, rule in CASH.items() if rule.search(goal)]


def kind(goal):
    """Which changing fact his question needs, or nothing. "Buy 100 dollars of bitcoin" and "open the gold price" are no questions."""
    goal = (goal or "").strip()
    if not 2 < len(goal.split()) < 60 or not ASKS.search(goal) or ORDER.search(goal):
        return ""
    if VALUE.search(goal) and not OVER.search(goal):
        named = things(goal)
        if not named and len(monies(goal)) > 1:
            return "rate"
        if not GIVEN.search(goal) and (any(name not in METALS for name, _ in named) or named and STRONG.search(goal) or THIS.search(goal) and re.search(r"(?i)\b(?:worth|price|cost|market cap| at|how much is th(?:is|at|e) (?:coin|token|share|stock))\b", goal) or re.search(r"(?i)\b(?:these|those) worth\b", goal)):
            return "price"
    return next((k for k, rule in KINDS if rule.search(goal) and not (k in ("open", "version", "score") and OVER.search(goal) or k == "score" and PAST.search(goal))), "")


def rule(goal, now=None):
    """Said to the brain with such a question, and with no other."""
    what = kind(goal)
    if not what:
        return tradinghours.rule(goal)
    hours = tradinghours.facts(goal, now)
    here = time.strftime("%z") or "+0000"
    return hours + (f"\nThe answer changes with time, so what you remember about it is out of date. (His clock is {here[:3]}:{here[3:]} from UTC.) Take it only from what this window, the talk or a page you read shows"
                    + (", and say the price or rate you used, digit for digit as it stands there" if what in ("price", "rate") else "") + ". If it stands nowhere, end with think web. Never from memory, and never an example or an assumption.")


def numbered(text):
    """Without the times of day, and "1 dollar 10" as 1.10 dollars."""
    return SPOKEN.sub(r"\1.\3 \2", CLOCK.sub(" ", text or ""))


def figures(text):
    return {x.replace(",", "") for x in FIGURE.findall(numbered(text))}


def stands(said, there, about=False):
    """Is this figure one of those that were read? "26.3" is 26.3.0. about: a price may be rounded, "about 48,300" for 48,312.55."""
    if said in there or not about and any(x.startswith(said + ".") for x in there):
        return True
    number = lambda x: float(x) if x.count(".") < 2 else None
    n = number(said)
    return n is not None and any((m := number(x)) is not None and (m == n or about and m and abs(m - n) / m < .003) for x in there)


def known(goal, texts):
    """Those of the texts that show a figure for what he asks about: his coin, his share, or for "this one" any price at all."""
    what, named = kind(goal), things(goal)
    if what == "rate":
        named = [(k, CASH[k]) for k in monies(goal)]
        return [t for t in texts if all(r.search(t) for _, r in named) and figures(t) - figures(goal)]
    if what == "price":
        return [t for t in texts if (all(r.search(t) for _, r in named)) and any(r.search(t) for r in CASH.values()) and figures(t) - figures(goal)]
    return [t for t in texts if t]


def sourced(say, goal, texts):
    """Does this answer rest on what was read? For a price or a rate one of its figures has to stand there as money, beside the thing he asked about. For the others every number and most of the names,
    and at least one of them: that it names a page is no proof."""
    what = kind(goal)
    if not what or tradinghours.facts(goal) and what == "open":
        return True                             # the hours were worked out here
    if GUESS.search(say or ""):
        return False
    there, numbers = known(goal, texts), figures(say) - figures(goal)
    if what in ("price", "rate"):
        read = {x for t in there for m in AMOUNT.finditer(numbered(t)) for x in figures(m[0])}
        return any(stands(x, read, True) for x in numbers)
    whole = "\n".join(there)
    names = {n.casefold() for n in NAME.findall(say or "")} - FILLER if what in ("score", "news") else set()       # elsewhere the numbers tell, and "Celsius" stands on no page
    names = {n for n in names if n not in goal.casefold()}
    found = [n for n in names if n in whole.casefold()]
    numbers = {n for n in numbers if n not in time.strftime("%Y %d").split() and n != time.strftime("%d").lstrip("0")}
    if not all(stands(n, figures(whole)) for n in numbers) or 2 * len(found) < len(names):
        return False
    return bool(numbers or found) or not names and any(r.search(whole) for k, r in KINDS if k == what)


def lookup(goal):
    """The words for the search, or nothing: then his question goes as it is, if it may."""
    what = kind(goal)
    if what == "price" and (named := things(goal)):
        name = named[0][0]
        return f"{name} {'stock ' if name not in ASSETS else ''}price in dollars"
    if what == "rate" and len(both := sorted(monies(goal), key=lambda k: CASH[k].search(goal).start())) == 2:
        if re.search(r"(?i)\bhow (?:many|much)\b", goal):
            both.reverse()                      # "how many yen for 200 euros"
        return f"{both[0]} to {both[1]} exchange rate"
    return None


THERE = ("\n\nThis changes with time, and nobody can look it up now but in what stands here. Answer only from it, never from memory, and never with an example or an assumption. Name the figure you used, digit for digit as it stands there, "
         "and where it is from, with the time when it was read earlier. If what they need stands nowhere here, or the page shows only a check for robots or a request for consent, reply only NO_SOURCE.")


def unknown(goal):
    """What he hears when nobody has it: no number, and what can be done."""
    what = dict(price="the current price", rate="the current rate", open="whether it is open", score="the score", weather="the weather there", version="the newest version").get(kind(goal), "that for now")
    return f"I don't know {what}, and I won't guess."


class Pages:
    """The last pages with prices and the like that were read in this talk. Only in memory, and gone with "forget the last ten minutes"."""

    def __init__(self):
        self.all = []                       # (when, program, title, address, text)

    def saw(self, window):
        text = str(getattr(window, "text", "") or "")[:ROOM] if window is not None else ""
        if FIGURE.search(text):
            at = str(getattr(window, "app", "") or ""), str(getattr(window, "title", "") or ""), str(getattr(window, "url", "") or "")
            self.all = [x for x in self.all if x[1:4] != at][-3:] + [(time.time(), *at, text)]

    def told(self, goal, hides):
        """[text] of those that say something about it, each with its time. hides: is that window private by now?"""
        out = [f"Read at {time.strftime('%I:%M %p', time.localtime(when)).lstrip('0')} on {title[:120]}:\n{text}" for when, app, title, url, text in self.all if time.time() - when < OLD and not hides(app, title, url)]
        return known(goal, out) if kind(goal) in ("price", "rate") and things(goal) + monies(goal) else out

    def clear(self):
        self.all = []
