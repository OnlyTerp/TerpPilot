"""Which part of an order he takes back or forbids while it is under way: "without the mail", "don't press Save", "leave the file", "not that one".

    split(goal)         the parts of an order, each in his own words
    read(text)          what these words take back, or None when they take nothing back
    Back.hits(part)     is this part meant?

Pure. words.forbids knows the bare "don't save it" for saving, sending and deleting; here an object is named, or another kind of deed. What is held because of it is in bars.py.
A wrong hit costs a part that he wanted, so an object has to be in the part, all of it. A correction ("not Rome, Paris") is none.
"""
import re

import tongue
import words

GROUPS = dict(save="save saves saved saving store stores storing", send="send sends sending mail mailing email emailing post posting submit submitting publish publishing share sharing reply replying message messaging tweet forward",
              delete="delete deletes deleting remove removing erase erasing trash discard wipe empty", write="write writing type typing fill filling enter entering put putting set setting change changing edit editing insert update replace append",
              add="add adding", copy="copy copying copied duplicate", move="move moving", rename="rename renaming", make="make making create creating build generate", press="press pressing click clicking hit tap", open="open opening launch show go switch",
              run="run running execute", start="start starting", play="play playing", close="close closing quit", get="download downloading install installing", out="print printing export exporting upload uploading attach attaching call calling")
VERB = {v: k for k, vs in GROUPS.items() for v in vs.split()}
ALIKE = {frozenset(x) for x in (("write", "make"), ("write", "add"), ("write", "save"), ("make", "save"), ("make", "add"), ("start", "play"))}
CHANGES = {"write", "make", "add", "save", "delete", "move", "rename", "copy"}
# What a thing is called without its name
KINDS = ((re.compile(r"\b(?:e-?mails?|mail|repl(?:y|ies)|messages?|text (?:to )?|send)\b"), "mail email e-mail message reply letter nachricht correo mensaje courriel messaggio mensagem".split()),
         (re.compile(r"\w\.[a-z][a-z0-9]{1,4}\b|\b(?:files?|documents?|sheets?|spreadsheets?|csv|pdf)\b"), "file files document copy datei archivo fichier arquivo ficheiro documento".split()),
         (re.compile(r"\b(?:timer|alarm|remind\w*)\b"), "timer alarm reminder countdown temporizador minuteur".split()),
         (re.compile(r"\blist\b"), "list liste lista item".split()),
         (re.compile(r"\b(?:press|click|hit)\b"), "button knopf boton bouton".split()),
         (re.compile(r"\b(?:tab|page|site|website)\b"), "tab page site website".split()))
SMALL = set("the a an my your our his her this that these those of to in into on onto at for from with and then also please just it its them they one ones some any all out up down der die das den dem ein eine el la los las un una le les une il lo gli o os as um uma".split())
POINTS = {"it", "that", "this", "them", "those", "these", "one", "part", "step", "last", "anything", "thing"}
TAIL = re.compile(r"(?: (?:yet|now|please|for now|just|right now|after all|though|at all|either|too|again|this time|anymore|any more|today|actually|thanks|part|step|bitte|jetzt|doch))+$")
VERBS = "|".join(sorted(VERB, key=len, reverse=True))
RULES = dict(
    en=((re.compile(rf"(?:don't|dont|do not|never|no need to|you don't (?:need|have) to|not)(?: you)?(?: (?:ever|just|even|bother to))? (?P<verb>{VERBS}|touch|bother)(?: (?P<obj>.+))?"), "dont"),
        (re.compile(r"(?:leave|keep) (?P<obj>.+?) (?:alone|as it is|as is|how it is|where it is|the way it is|there|untouched|unchanged|be|out|off)"), "leave"),
        (re.compile(r"(?:leave|take) (?:out|off) (?P<obj>.+)"), "without"), (re.compile(r"take (?P<obj>.+?) (?:out|off)"), "without"),
        (re.compile(r"(?:without|skip|drop|omit|scrap|scratch|forget(?: about)?|cancel|never ?mind|except(?: for)?|hold off on|(?:i|we) (?:don't|do not|no longer) (?:want|need)|no|not) (?P<obj>.+)"), "without"),
        (re.compile(r"(?:leave|keep) (?P<obj>.+)"), "leave")),
    de=((re.compile(r"(?:ohne|kein\w*|nicht) (?P<obj>.+)"), "without"), (re.compile(r"lass (?P<obj>.+?)(?: (?:weg|in ruhe|so|aus))?"), "leave")),
    es=((re.compile(r"sin (?P<obj>.+)"), "without"), (re.compile(r"deja (?P<obj>.+?)(?: como esta)?"), "leave")),
    fr=((re.compile(r"sans (?P<obj>.+)"), "without"), (re.compile(r"laisse (?P<obj>.+?)(?: comme ca)?"), "leave")),
    pt=((re.compile(r"sem (?P<obj>.+)"), "without"), (re.compile(r"deixa (?P<obj>.+?)(?: como esta)?"), "leave")),
    it=((re.compile(r"senza (?P<obj>.+)"), "without"), (re.compile(r"lascia (?P<obj>.+?)(?: cosi)?"), "leave")))
STARTS = set("""add adjust align append apply arrange attach bold build calculate call cancel change check clean clear click close combine commit compress connect convert copy count create crop delete download draw duplicate edit empty enter export extract
fill filter find fix format generate go hide highlight insert install launch list make mark merge minimize maximize move mute name open paste pause play post press print pull push put read remind remove rename replace reply resize rotate run save scroll search select send set
share show sort start stop switch take tell text total translate turn type undo unmute unzip update upload wake write zip mail email""".split())
SHORT = re.compile(r"(?i)(?:^|\W)(?:mr|mrs|ms|dr|prof|st|no|vs|jr|sr|[a-z])$")          # "Mr. Patel" is no end of a sentence
JOIN = re.compile(r"(?i)[.;!?]\s+|,\s*(?:and |then )*|\s+(?:and then|and also|and|then|after that|also)\s+")
LEAD = re.compile(r"(?i)^(?:\W|\b(?:okay|ok|so|now|then|also|and|but|just|please|first|finally|lastly|after that|can you|could you|would you|will you|i want you to|i need you to|hey|terp ?pilot|terp)\b)+")


SETS, ALSO = re.compile(r"(?i)(?:set|change|switch) .+ to "), re.compile(r"(?i)(?:the )?([\w-]+)(?: [\w-]+)? to \S")


def split(goal):
    """A cut only where the next words begin something new to do: "add milk, eggs and bread to my list" and "an hour and ten minutes" stay whole."""
    goal, out, at, sets = str(goal or ""), [], 0, []
    for m in JOIN.finditer(goal):
        if SETS.match(LEAD.sub("", goal[at:m.start()])) and (also := ALSO.match(goal[m.end():])) and also[1].casefold() not in STARTS and "," not in m[0]:        # "set Region to Rome and Size to large": the second borrows the verb
            out.append(goal[at:m.start()])
            at = m.end()
            sets.append(len(out))
            continue
        first = re.match(r"[a-z]+", LEAD.sub("", goal[m.end():]).casefold())
        if goal[:m.start()].count('"') % 2 or not (first and first[0] in STARTS) and not m[0].strip().startswith((".", ";", "!", "?")):
            continue
        if m[0].startswith(".") and SHORT.search(goal[:m.start()]):
            continue
        out.append(goal[at:m.start()])
        at = m.end()
    out.append(goal[at:])
    out = ["set " + x if i in sets else x for i, x in enumerate(out)]
    return [y for x in out if (y := LEAD.sub("", x).strip(" .,;!?"))]


def tokens(text):
    text = words.stop_text(str(text or "")).replace("\u2019", "'")
    return [w for w in re.findall(r"[\w'-]+", re.sub(r"[_.]", " ", text)) if w.strip("'-")]


def stem(w):
    return w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w


def groups(part):
    """What this part does: its verb, and for a button what the button does."""
    said = tokens(part)
    first = next((VERB[w] for w in said if w in VERB), "")
    if first != "press":
        return {first} - {""}
    return {first} | {VERB[w] for w in said[1:] if w in VERB}


def called(part):
    low = str(part).casefold()
    return {stem(w) for w in tokens(part)} | {stem(w) for rule, names in KINDS if rule.search(low) for w in names}


class Back:
    """how: dont, without or leave; group: the deed he names; names: the words of the thing; vague: "it", "that one"; only: nothing else was said."""

    def __init__(self, how, verb, obj, only=True):
        self.how, self.verb, self.group, self.only = how, verb, VERB.get(verb, ""), only
        self.names = {stem(w) for w in tokens(TAIL.sub("", " " + obj)) if w not in SMALL and w not in POINTS}
        self.vague = not self.names

    def one_of(self, part):
        """Is it only one of several things in this part: Carla in "write Anna, Ben, Carla and David"? Then the others are still wanted. "Without the mail" is about the part itself."""
        things = [{stem(w) for w in tokens(x)} for x in re.split(r"(?i),|\s(?:and|und|y|e|et)\s", str(part))]
        return len(things) > 1 and bool(self.names) and not any(self.names & {stem(n) for n in names} for _, names in KINDS) and sum(self.names <= x for x in things) == 1

    def hits(self, part, bound=""):
        """bound: the part that was being done when he said it, for "not that one"."""
        does = groups(part)
        if self.group and self.group != "press" and not (self.group in does or self.names and any(frozenset((self.group, g)) in ALIKE for g in does)):
            return False
        if self.vague and self.group in ("save", "send", "delete"):
            return "press" in does              # else a part of it stays wanted, as a draft that is not sent: bars.py holds just that act
        if self.vague:
            return bool(self.group and self.group != "press") or bool(bound) and bound == part
        if self.how == "leave" and not does & (CHANGES | {"send", "press"}):
            return False
        there = called(part)
        return all(n in there or VERB.get(n) in does and VERB.get(n) != "press" for n in self.names)


# "Leave out the last one": one of those that a part is about, and which that is only the brain can tell. The part itself stays wanted
ONE = re.compile(r"(?i)\b(?:first|last|second|third|fourth|other|remaining) (?:one|two|three|four|few|ones|name|file|line|row|item)s?\b|\b(?:erste|letzte|zweite|dritte|vierte|andere)[nrsm]?\b(?! (?:teil|schritt))")


def read(text):
    if not isinstance(text, str) or len(text) > 180 or "?" in text or tongue.QUOTATION.search(text) or ONE.search(text):
        return None
    lang, found, rest = tongue.code if tongue.code in RULES else "en", None, []
    for said, ways in words._bar_parts(text, lang):
        hit = None
        for way in ways:
            for rule, how in RULES[lang]:
                if m := rule.fullmatch(way):
                    d = m.groupdict()
                    hit = Back(how, d.get("verb") or "", d.get("obj") or "")
                    break
            if hit:
                break
        if hit and not found:
            found = hit
        elif not hit:
            if not found:
                return None                     # it begins with something else, and what he forbids there is said about that
            rest.append(said)
    if found:
        found.only = not rest
    return found


ANEW = re.compile(r"(?:(?:yes|okay|ok|no|but|and|now|actually|please|wait|well|oh|do|you can|go ahead and|sure|alright|after all|then) )*")


def wants(text, part):
    """"Okay, add the milk after all": his later order brings this part back."""
    if read(text) or "?" in text or tongue.QUOTATION.search(text):
        return False
    said = tokens(text)
    rest = tokens(TAIL.sub("", ANEW.sub("", " ".join(said) + " ", count=1).rstrip()))
    if not rest or rest[0] not in VERB or VERB[rest[0]] not in groups(part):
        return False
    names = {stem(w) for w in rest[1:] if w not in SMALL and w not in POINTS}
    return names <= called(part)
