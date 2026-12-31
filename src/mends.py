"""He changes his mind about what he has just asked for: "send this to Alex ... actually, make that Sam". What is taken back, and in which request.

    replaced(before, said)      ("Alex", "Sam"), or nothing. "Make it fast" replaces nothing in "tell Codex to fix the login"
    points(said)                he only says that it was the wrong one: "not him", "the other one"
    which(said, requests)       the number of the request that is meant, ASK if that is not certain, or nothing

A person replaces a person, an app an app, an amount an amount and a day a day. The words of the other languages are in languages.toml under [xx.mends].
"""
import functools
import re

import dictate
import tongue
import words

ASK = "ask"
CAPITAL = r"A-Z\u00c0-\u00d6\u00d8-\u00de"
HONOR = r"(?:(?:Mrs?|Ms|Dr|Prof|Herr|Frau|Se\u00f1ora?|Madame|Monsieur|Signora?)\.? )?"
NAME = re.compile(rf"{HONOR}[{CAPITAL}][\w'\u2019-]*(?: {HONOR}[{CAPITAL}][\w'\u2019-]*)*")
MONEY = re.compile(r"(?i)[$\u20ac\u00a3]|\b(?:dollars?|euros?|bucks|pounds|quid|cents?|d\u00f3lares|libras|livres|dollari|sterline|pfund|reais|pesos)\b")
UNIT = r"(?: ?(?:\u20ac|\u00a3|\$|%|(?:dollars?|euros?|bucks|pounds|quid|d\u00f3lares|libras|livres|dollari|sterline|pfund|reais|pesos|uhr|heures?|horas?|ore)\b))?"
AGENT = re.compile(r"(?i)(?:hermes(?: agent)?|omp|t3(?: code)?|codex|claude(?: code)?|grok(?: ?bot)?|antigravity|tern)")
# One word that says how it should be, and names nobody: "make that short"
MANNER = re.compile(r"(?i)\w+(?:er|est|ly|ing)$|(?:fast|quick|short|brief|long|big|small|bold|loud|quiet|clean|simple|clear|nice|good|great|perfect|cool|wrong|right|fine|done|urgent|private|public|formal|casual|funny|dark|light|red|blue|green|black|white|"
                    r"yellow|orange|purple|pink|gray|grey|nothing|nobody|none|everything|everyone|anything|both|all|enough|half|double|louder|less|more|again|later|now|first|last|next|rush|hurry|worries|problem)$")
ENGLISH = dict(
    fill=["um", "uh", "oh", "hey", "please", "yes", "yeah", "ok", "okay", "well"],
    turns=["no", "nope", "nah", "wait", "sorry", "actually", "rather", "oops", "whoops", "correction", "scratch that", "my (bad|mistake)"],
    says=["i mean", "i meant", "i said", "that should (be|have been)"], changes=["(make|change) that[ to]", "(make|change) this[ to]"],
    makes=["make it", "change it[ to]"],
    weak=["it's", "that's", "send (it|that|this)", "use"],
    to=["to", "for", "with"], at=["on", "in", "at", "via", "by"],
    tells=["tell", "ask", "message", "text", "email", "mail", "call", "ping", "pay", "invite"],
    opens=["open", "launch", "start", "close", "quit", "play", "switch to", "go to"],
    sends=["send", "tell", "ask", "message", "text", "email", "mail", "write", "reply", "forward", "post", "pay", "share", "invite"],
    no=["not"], but=["but"], ends=["instead", "please", "thanks", "thank you", "sorry"], rather=["instead"],
    points=["[to ](the|that) other (one|guy|person|chat|thread|contact)", "[to ]the other", "not (him|her|them|that one|that (guy|person|chat|thread))", "[to ]some(one|body) else", "[the |that's the |that was the ]wrong (one|person|guy|recipient|chat|thread|contact)"])


class Mends:
    """The words of one language, made into patterns."""

    def __init__(self, code):
        d = {**dict.fromkeys(ENGLISH, ()), **(ENGLISH if code == "en" else tongue.ALL[code].get("mends", {}))}
        one = lambda *keys: "|".join(sorted({re.escape(x).replace("\\ ", " ").replace("'", "['\u2019]?") for k in keys for p in d[k] for x in tongue.spread(p) if x}, key=len, reverse=True)) or "(?!)"
        was = rf"(?:{one('no')})\s+(?P<was>[^,.;!?]{{1,40}}?)\s*(?:[,.;]\s*(?:(?:{one('but')})(?!\w)\s*)?|\s(?:{one('but')})\s)\s*"        # "not Alex, Sam", "no a Alex, sino a Sam"
        turn = rf"(?:(?:{one('fill', 'turns')})(?!\w)\W*)*"
        lead = rf"(?:(?!{was.replace('?P<was>', '?:')})(?:{one('fill', 'turns')})(?!\w)\W*)*"
        self.head = re.compile(rf"(?i)\W*(?P<lead>{lead}(?:{was})?{turn})(?:(?P<says>{one('says')})(?!\w)\W*|(?P<changes>{one('changes')})(?!\w)\W*|(?P<makes>{one('makes')})(?!\w)\W*|(?:{one('weak')})(?!\w)\W*)?{turn}(?:(?P<to>{one('to')})\s+|(?P<at>{one('at')})\s+)?")
        self.sure = re.compile(rf"(?i)(?<!\w)(?:{one('turns')})(?!\w)")
        self.tail = re.compile(rf"(?i)(?:(?! (?:{one('ends')})(?!\w)) (?:{one('to', 'at')}) [^,.!?;]{{1,30}}?)?(?P<ends>(?:[\s,]+(?:{one('ends')}|(?:{one('no')}) [^,.!?;]{{1,40}}))*)[\s.!?\u2026]*")
        self.rather = re.compile(rf"(?i)(?<!\w)(?:{one('rather', 'no')})(?!\w)")
        self.person = re.compile(rf"(?i)(?:^|.*[^\w])(?:{one('to', 'tells')})\s+$", re.S)
        self.app = re.compile(rf"(?i)(?:^|.*[^\w])(?:{one('at')})\s+$", re.S)
        self.opened = re.compile(rf"(?i)(?:^|.*[^\w])(?:{one('opens')})\s+$", re.S)
        self.slot = re.compile(rf"(?<!\w)(?:{one('to', 'tells', 'at')})\s+(?=[a-z])", re.I)
        self.told = re.compile(rf"(?i)(?:^|.*[^\w])(?:{one('tells')})\s+[\w'\u2019-]+(?: [\w'\u2019-]+)?\s+$", re.S)
        self.sends = re.compile(rf"(?i)(?<!\w)(?:{one('sends', 'tells')})(?!\w)")
        self.only = re.compile(rf"(?i)\W*{turn}(?:(?:{one('says', 'weak')})(?!\w)\W*)?(?:{one('points')})(?:\W+(?:{one('ends')}))*\W*")
        self.bare_no = re.compile(rf"(?i)(?<!\w)(?:no|{one('no')}) $")
        when, numbers = tongue.ALL.get(code, {}).get("when", {}), tongue.ALL.get(code, {}).get("numbers", {})
        days = [x for y in (*when.get("week", ()), *(when.get("days", {}).get(k, [""])[0] for k in ("today", "tomorrow", "tonight"))) for x in y.split("|") if x]
        counts = [*numbers.get("words", ())[2:], *(k for k, v in numbers.get("more", {}).items() if v > 1)]
        rule = lambda some: re.compile(rf"(?i)(?<!\w)(?:{'|'.join(map(re.escape, sorted(some, key=len, reverse=True)))})(?![\w-])")
        self.kinds = [dictate.KINDS[0], dictate.KINDS[1], re.compile(rf"(?:{dictate.KINDS[2].pattern}){UNIT}", re.I)] if code == "en" else [rule(days or ["\0"]), rule(when.get("months") or ["\0"]), re.compile(rf"(?:(?<![\w.,:$\u20ac\u00a3])[$\u20ac\u00a3]?\d[\d.,:]*(?<=\d)|(?<!\w)(?:{'|'.join(map(re.escape, sorted(counts, key=len, reverse=True))) or '(?!)'})(?!\w)){UNIT}(?![\w-])", re.I)]


@functools.lru_cache(None)
def of(code):
    return Mends(code)


def spoken():
    """English, and the language in force if its words are known."""
    return [of("en")] + ([of(tongue.code)] if tongue.code != "en" and tongue.ALL.get(tongue.code, {}).get("mends") else [])


def known_app(name):
    import split                                # here, because most requests need none of this
    return bool(re.fullmatch(rf"(?i)(?:{split.KNOWN})", name))


def roles(m, front, name):
    """What the words in front of a name and the name itself say about it."""
    got = {"person", "app"} if AGENT.fullmatch(name) else {"app"} if known_app(name) else set()
    return got | ({"person"} if m.person.match(front) else {"at"} if m.app.match(front) else {"opened"} if m.opened.match(front) else set())


def plain(word):
    """A small word that can be nobody's name here."""
    return word in dictate.STARTS | dictate.JOINS | dictate.VERBS | words.SMALL or bool(MANNER.fullmatch(word)) or words.only_answer(word) or words.has_order(word) or words.has_order(word + " it")


def named(m, text):
    """The names in a request, with what they are: a person, an app. Typed without capitals only right behind "to", "tell" or "in"."""
    found, begin = [], [0, *(x.end() for x in re.finditer(r"[.!?]\s+|\n", text))]
    for x in NAME.finditer(text):
        at, name = x.start(), x[0]
        while name and (name.split()[0].casefold() in dictate.STARTS or at in begin):          # "Ask Tom": the first word of a sentence is no name for that
            first = len(name.split()[0]) + 1
            at, name = at + first, name[first:]
        if name and not any(k.fullmatch(name) for k in m.kinds):
            found.append((at, name))
    for x in m.slot.finditer(text):
        if m.told.match(text[:x.start()]):
            continue                            # "tell codex to check it"
        word = re.compile(r"[^\W\d_][\w'\u2019-]*").match(text, x.end())
        if word and word[0][:1].islower() and not plain(word[0]) and not any(k.match(word[0]) for k in m.kinds) and not (m.slot.match(text, x.end()) or m.person.match(word[0] + " ")):
            found.append((x.end(), word[0]))
    return [(name, roles(m, text[:at], name)) for at, name in sorted(found)]


def parse(m, said, *, bare=False):
    """(kind, new, what it can be, sure): what he names in the place of something. kind: 0 a day, 1 a month, 2 a number, "name". Nothing if he names nothing or goes on with more."""
    said = said.strip()[:200]
    x = m.head.match(said)
    rest, before = said[x.end():], said[:x.end()]
    if not rest or re.search(r"[\"\u201c\u201d\u00ab\u00bb]", said):
        return
    cue = x["says"] or x["changes"] or x["makes"] or x["was"] or m.sure.search(x["lead"] or "")
    what = lambda name: roles(m, "", name) | ({"person"} if x["to"] else {"at"} if x["at"] else set()) or {"person"}
    for n, rule in [*enumerate(m.kinds), ("name", NAME)]:
        new = rule.match(rest)
        end = new and m.tail.fullmatch(rest, new.end())
        if not end or not (cue or bare or m.rather.search(end["ends"])):
            continue
        name = new[0].rstrip(".")
        if n == "name":
            begins = not before.strip() or before.rstrip()[-1:] in ".!?\u2026"       # there every word has a capital
            if name.split()[0].casefold() in dictate.STARTS or " " in name and words.has_order(name) or words.only_answer(name) or begins and (MANNER.fullmatch(name) or words.has_order(name)):
                continue
        yield n, name, what(name)
        if n in (0, 2):
            return                              # Thursday is nobody. April may be
    # Typed without capitals: "make that sam". "Make it short" and "no rush" name nobody
    word = re.match(r"[^\W\d_][\w'\u2019-]*", rest)
    end = word and word[0][:1].islower() and m.tail.fullmatch(rest, word.end())
    if (end and (cue or m.rather.search(end["ends"])) and not (x["makes"] and not (x["lead"] or x["to"])) and not m.bare_no.search(before) and not plain(word[0])
            and (m is of("en") or x["says"] or x["to"] or x["at"])):
        yield "name", word[0], what(word[0])


def fits(m, before, said):
    """The same as fit(), also when he says something else first: "what time is it? Actually, make that Sam". Not when it mends that very sentence: "send 4 to Bob, no, 5"."""
    if got := fit(m, before, said):
        return got
    for x in re.finditer(r"[.!?\u2026;,:]\s+", said[-400:]):
        front, rest = said[-400:][:x.start()], said[-400:][x.end():]
        if (got := fit(m, before, rest)) and not ((own := fit(m, front, rest)) and own[2] > 1):
            return got


def fit(m, before, said, *, bare=False):
    """(old, new, how well): 3 the same kind, 2 an agent for an app, 1 perhaps"""
    if got := words.swaps(before, said):        # he names both himself
        return *got, 3
    best = None
    for kind, new, what in parse(m, said, bare=bare):
        if kind != "name":
            olds = [x[0] for x in m.kinds[kind].finditer(before[-1000:])]
            if olds and olds[-1].casefold() != new.casefold():
                return olds[-1], new, 3 if kind != 2 or bool(MONEY.search(new)) <= bool(MONEY.search(olds[-1])) else 1
            continue
        for old, was in reversed(named(m, before)):
            if old.casefold() == new.casefold():
                continue
            well = 3 if what & was - {"app"} or "app" in what & was and not AGENT.fullmatch(new) or "at" in what and "app" in was or "app" in what and "at" in was else 2 if what & was else 1 if not was or "at" in was else 0
            if bare and "opened" in was:
                well = max(1, well)          # a different title after “play …”
            if well > (best[2] if best else 0):
                best = old, new, well
    return best


def replaced(before, said):
    """What these words take back in the request before them and what they name in its place. Nothing unless both are of one kind."""
    got = next((x for m in spoken() if (x := fits(m, before, said))), None)
    return got and got[:2]


def bare(before, said):
    """A name or a number on its own, while the original is still waiting to leave.
    Enough to withhold, never to choose a recipient or grant permission."""
    if not before or not said or len(said) > 60 or not words.goes_on(before, said):
        return False
    return any(fit(m, before, said, bare=True) for m in spoken())


def called(said):
    """What stands behind "no" or "make that", if it could be the title of a chat: "the Roblox economy chat"."""
    for m in spoken():
        x = m.head.match(said.strip())
        if x["says"] or x["changes"] or x["makes"] or x["was"] or m.sure.search(x["lead"] or ""):
            rest = re.split(r"[,;:!?\u2026]|\.(?:\s|$)", said.strip()[x.end():])[0]
            return re.sub(r"(?i)(?:\s+(?:instead|please))+$", "", rest)


def points(said):
    return any(m.only.fullmatch(x) for m in spoken() for x in (said.strip(), *re.split(r"[.!?\u2026;]\s+", said.strip())[1:]))


def outgoing(request):
    return any(m.sends.search(request) for m in spoken())


def which(said, requests):
    """In the newest one that has such a thing. ASK: it fits none for certain and more than one perhaps, or he only says that it was the wrong one."""
    got = [next((x for m in spoken() if (x := fits(m, r, said))), None) for r in requests]
    best = max((x[2] for x in got if x), default=0)
    if best:
        some = [n for n, x in enumerate(got) if x and x[2] == best]
        return some[-1] if best > 1 or len(some) == 1 else ASK
    return ASK if points(said) and any(map(outgoing, requests)) else None
