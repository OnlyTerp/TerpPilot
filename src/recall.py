"""What he asked of Hermes, OMP or T3 Code, taken back or moved to another of them before it has left.

A request is a flight from the moment it is looked at until some seconds after it went out. "No, wait" and "no, I meant Hermes" are about that flight and are
never a request for the brain. What counts is when he said it, and not who is first at the lock: while words of his are still being read or weighed, nothing leaves, see Flight.leave."""
import contextlib
import difflib
import functools
import re
import threading
import time

import addressed
import likely
import mends
import words

APPS = "hermes", "omp", "t3"
LISTEN = 4.0            # seconds a message waits at most while he is talking, by the sound: what he said in them can be read much later
UNREAD = 30.0           # and by the clock. When nobody has read his words by then, the message stays here and he is told
LATELY = 20.0           # so long after it went out "no, wait" is still about it
NAMED = 60.0            # and "not Hermes, OMP", which can be about nothing else
AGAIN = 8.0             # so long after he took it back he may still say who should get it
SOON = 1.2              # he may go on after "No, wait": the answer comes when he does not
WHO = "I have not sent it. Who should get it?"         # no names in it: his answer would be taken for its own voice
OFFER = 30.0            # seconds "Should Hermes get it as well?" is open

_TELL = re.compile(r"(?i)\W*(?:(?:oh|um|uh|ah|please|okay|ok|sorry|no|nope|wait|actually|just|bitte|nein|non|não|nao)\W+)*(?:"
                   r"(?:do not|don'?t|don’t) (?:send|do|submit) (?:it|that|this)(?: (?:yet|now|please))?|not yet|take (?:it|that) back|"
                   r"(?:schick|sende?) (?:es|das|sie) (?:noch )?nicht(?: ab)?|noch nicht|doch nicht|lieber nicht|"
                   r"no l[oa] (?:env[ií]es|mandes)|todav[ií]a no|mejor no|"
                   r"ne l['’ ]?(?:envoie|envoyez) pas|pas encore|finalement non|"
                   r"n[ãa]o (?:o |a )?(?:envi[ae]s?|mand[ae]s?)(?: isso)?|ainda n[ãa]o|melhor n[ãa]o|"
                   r"non (?:inviarl[oa]|mandarl[oa]|inviare|mandare)|non ancora|meglio di no)\W*")
_WAITS = re.compile(r"(?i)\W*(?:(?:oh|um|uh|ah|no|nope|nah|nein|non|não|nao|please|just|okay|ok)\W+)*(?:wait|hold on|hang on|hold it|one (?:second|moment|sec)|just a (?:second|moment|sec)|"
                    r"warte|moment|halt|espera|espere|attends|attendez|aspetta|aspetti|un momento|un moment|um momento)"
                    r"(?:\W+(?:wait|hold on|no|a (?:second|moment|sec|minute)|mal|kurz|bitte|please|nein|non|não|nao|un (?:momento|moment|attimo)|um (?:momento|pouco)))*\W*")
# "No, check the build instead": he wants something else, and says it behind a no
_ELSE = re.compile(r"(?i)\W*(?:(?:oh|um|uh|ah|actually|wait)\W+)*(?:(?:no|nope|nah|nein|non|não|nao)\s*[,.;:!\u2013\u2014-]|sorry\b|i meant?\b|ich (?:meine|meinte)\b|"
                   r"(?:quiero|quise) decir\b|je (?:veux|voulais) dire\b|(?:quero|quis) dizer\b|(?:intendevo|volevo dire)\b)")
_MISHEARD = "cancel that", "cancel it", "no wait", "never mind", "scratch that", "don't send it", "don't send that"
_NAMES = dict(hermes=r"hermes", omp=r"o[ .-]*m[ .-]*p", t3=r"(?:t(?:ee|ea|e)?[ -]?(?:3|three)|tiki)[ -]?code")

_ANY = "(?:" + "|".join(_NAMES.values()) + ")"
_NOT = re.compile(rf"(?i)\W*(?:(?:no|nope|nein|non|não|nao|sorry|wait|oh)\W+)*(?:not|no|nicht|pas|non|não|nao)\s+(?:(?:to|for|an|für|a|à|para|per)\s+)?(?P<out>{_ANY})(?:\W+(?:(?:but|sondern|mais|sino|mas|ma|to|an|a|à)\s+)*(?P<app>{_ANY}))?\W*")
# "I said OMP", "that was for OMP", "OMP instead of Hermes", "wrong one, OMP"
_SAID = re.compile(rf"(?i)\W*(?:(?:no|nope|nein|non|não|nao|sorry|wait|oh|actually)\W+)*(?:"
                   rf"(?:i (?:said|meant|want(?:ed)?)|(?:it|that|this)(?:['’]s| is| was)(?: meant)? for|(?:the )?wrong (?:one|agent|app)|ich (?:sagte|wollte|meinte)|das (?:war|ist) für|falsch|"
                   rf"(?:he dicho|dije|quería|era para)|(?:j['’]ai dit|je voulais|c['’]était pour)|(?:ho detto|volevo|era per)|(?:eu )?(?:disse|queria)|era para o)\W+(?:to\s+)?(?P<said>{_ANY})(?:\W+(?:and\s+)?not\s+(?:to\s+|for\s+)?{_ANY})?|"
                   rf"ich habe\s+(?P<habe>{_ANY})\s+gesagt|(?:to\s+|for\s+)?(?P<rather>{_ANY})\s+(?:instead of|rather than|statt|en vez de|au lieu de|invece di|em vez de)\s+{_ANY}|"
                   rf"{_ANY}\s+(?:no|nicht|pas|não|nao)\W+(?:(?:a|an|à|para)\s+)?(?P<then>{_ANY}))(?:\W+please)?\W*")
# The name was not understood, but that it is another one was
_WHO = re.compile(r"(?i)\W*(?:(?:no|nope|wait|sorry|actually|oh)\W+)+(?:ask|tell|use|give (?:it|that) to|send (?:it|that) to)\s+(?:[\w'’.-]+\s+){1,3}instead\W*")
# "Hey Hermes, no wait, ...": there is no task yet that this could be a part of. Behind one it can be, "check the login page. No wait, the settings page", and that goes along
_NO_WAIT = re.compile(r"(?i)\W*(?:(?:oh|um|uh)\W+)*(?:no\W+wait|wait\W+no|no\W+way)\s*[,.;:!\u2013\u2014-]")
_CALLS = re.compile(rf"(?i)(?:^|[\s,.;:!?])(?:(?:no|nope|wait|sorry|actually|nein|non|não|nao)\W+)+(?P<rest>hey[ ,]+{_ANY}\b.+)$")


def _app(name):
    return next((app for app, how in _NAMES.items() if re.fullmatch(rf"(?i)\W*(?:the )?{how}(?: agent)?\W*", name)), "")


def asked(text):
    """The app, what it should do and how, if these words ask one of the three for something."""
    from agents import _addressed
    got = _addressed(addressed.plain(text))
    return got if got and got[0] in APPS and got[1] in ("ask", "new") and got[2] else None


def other(text):
    """The app he names instead: "No, I meant Hermes", "not OMP, Hermes", "to T3 Code instead"."""
    if got := _NOT.fullmatch(text):
        return got["app"] and _app(got["app"]) or ""
    if got := _SAID.fullmatch(text):
        return _app(next(filter(None, got.groups())))
    for app in APPS:
        if got := mends.replaced(f"Tell {addressed.NAMES[app]} to draft a test plan.", text):
            return _app(got[1])
    match = re.fullmatch(r"(?i)\W*(?:(?:no|wait|sorry|actually|oh)\W+)*(?:ask|tell|use|give it to|send it to)\s+(.+?)(?:\s+to do (?:it|that))?(?:\s+instead)?\W*", text)
    return match and (re.match(r"(?i)\W*(?:no|wait|sorry|actually)\b", text) or re.search(r"(?i)\binstead\W*$", text)) and _app(match[1]) or ""


# Which names stand in a correction and which of them he rules out. Every other word in it has to be one of these, so an ordinary sentence with a name is never one
_FILL = set("""no nope nah not wait sorry actually oh um uh ah well please okay ok i i'm im in on meant mean said say want wanted it it's its that that's thats this was is for to the send give use ask tell do instead of rather than
wrong one agent app but and an a code't nein nicht warte doch ich meinte meine sagte wollte habe gesagt es das war ist für an sondern lieber statt anstatt bitte falsch schick sag frag nimm der die dem den
quise quiero decir dije dicho he era es para sino en vez lugar de perdón espera al el la mejor non pas attends je j'ai ai voulais veux dire dit c'était c'est pour mais au lieu plutôt que à le pardon
aspetta intendevo volevo ho detto per ma invece di scusa il lo é era não nao espera quis quero dizer disse eu queria mas em ao invés o do desculpa""".split())
_MARKS = set("no nope nah not wait sorry actually meant said wrong instead rather nein nicht warte doch meinte sagte wollte gesagt sondern lieber statt anstatt falsch quise dije dicho sino perdón espera non pas attends voulais dit plutôt pardon aspetta intendevo volevo detto invece scusa não nao quis disse invés desculpa".split())
_CLAIMS = re.compile(r"(?i)\b(?:for|was|want(?:ed)?|für|war|wollte|quería|era|voulais|pour|volevo|queria)\b")
_STATES = re.compile(rf"(?i){_ANY}\s+(?:is|isn't|was|ist|war|es|est|è|é)\b")        # "Hermes is not OMP"
_PREP = r"(?:(?:to|for|with|in|the|an|für|a|al|el|à|le|pour|per|il|para|o|ao)\s+){0,2}"
_AWAY = re.compile(rf"(?i)(?:\b(?:not|nicht|pas)\W+|\b(?:instead of|rather than|statt|anstatt|en vez de|en lugar de|au lieu de|plut[oô]t que|invece di|em vez de|ao inv[eé]s de)\s+){_PREP}$")
_NO = re.compile(rf"(?i)\b(?:no|non|não|nao)\s+(?P<to>{_PREP})$")
_BACK = re.compile(r"(?i)\s+(?:no|nicht|pas|non|não|nao|not)\s*(?:[,.;!]|$)")
_I_MEANT = re.compile(r"(?i)\W*(?:(?:no|nope|nah|wait|sorry|actually|oh|if|nein|non|não|nao)\W+)*(?:i (?:meant?|said)|ich (?:meinte|sagte)|quise decir|dije|he dicho|je voulais dire|j['’]ai dit|intendevo|volevo dire|ho detto|quis dizer|eu disse)\W+(?P<rest>.+)")
# A name alone, however the "Hey" was written down, begins a new request: "A T3 Code."
# "Not Alex." holds a message that has not left. "Not a problem" and "No rush, I need coffee" take nothing back
_NOT_THAT = re.compile(r"(?i)(?:not|nicht) (?!(?:a |an |eine? |so |that |too )?(?:problem|worries|idea|way|bad|bothered|really|yet|schlimm|schlecht|eilig|wichtig)\b)[\w'\u2019 -]{1,40}[.!]?")
_BARE = re.compile(rf"(?i)\W*(?:(?:hey|hay|he|hi|hello|a|ay|aye|eh|ey|8|okay|ok|yo|oh|um|uh|uhm|well|so|and|then|now|also|und|dann|et|puis|y|e|poi|then|the|they|may|pay|say|use|ask|tell)\W+){{0,3}}(?P<app>{_ANY})\W*")
# He says where it goes, also without a no before it: "send it to OMP". Or "I'm in OMP", which is how "I meant OMP" is written down
_TOWARDS = re.compile(r"(?i)\W*(?:(?:send|give|schick|gib)\b|(?:to|an)\s|i['’]?m (?:in|an?|on)\b)")
# "No, wait" as the speech model writes it now and then. Only while the message is still here
_NO_WAY = re.compile(r"(?i)\W*(?:no|now|know)\W+(?:way|wait|weight|bye)(?:\W+(?:to|too|don['’]?t|do not|no|wait))*\W*")
_NO_THEN = re.compile(r"(?i)\W*(?:(?:oh|um|uh|sorry|actually)\W+)*(?:(?:no|now|know)\W+(?:way|wait|weight)|wait\W+no|no\b(?=\s*[,.;:!\u2013\u2014-]))\W*")
_ASKS_WHO = re.compile(r"(?i)(?:ask|tell|use|give it to|send it to|i mean[t]?)(?:\W+(?:o|oh|on|in|for))?\W*")
_SWITCHES = "askomp", "askompinstead", "tellomp", "useomp", "askhermes", "askhermesinstead", "tellhermes", "askt3kode", "askt3kodeinstead", "tellt3kode"
_NO_FIRST = re.compile(r"(?i)\W*(?:no|nope|nein|non|não|nao)\b")
_PAUSE = re.compile(r"[\s.,;!\u2026]+$")
_ASKED = re.compile(rf"(?i)(?<!\w){_ANY}(?!\w)")
# One of these alone is the beginning of a sentence, and nothing that anybody has asked for
_BEGINS = set("i i'm it's that's to for ich das es für an je j'ai c'est pour à he era para a ho per eu".split())


def correction(text, origin=""):
    """Of words that are nothing but a correction: the app that should get it or "", those he rules out, and whether he names any. None for all else.
    origin: who had the request. That one is never the answer: he is taking it away from there."""
    names = [(m.start(), m.end(), _app(m[0])) for m in _ASKED.finditer(text)]
    rest = re.sub(r"[^\w'’]+", " ", _ASKED.sub(" ", text)).lower().replace("’", "'").split()
    if text.strip().endswith("?") or _STATES.search(text) or not (names or rest) or any(w not in _FILL for w in rest):
        return None
    out, others = set(), {app for *_, app in names} - {origin}
    for i, (a, b, app) in enumerate(names):
        before, next_ = text[:a], names[i + 1][2] if i + 1 < len(names) else ""
        away, no = _AWAY.search(before), _NO.search(before)
        if away and i and names[i - 1][2] == origin and not before[names[i - 1][1]:away.start()].strip() and re.search(r"[,.;]", away[0]):
            away = None                         # "Hermes not. T3 Code"
        if away or no and (app == origin or no["to"].strip() or others - {app}) or next_ != origin and _BACK.match(text, b):
            out.add(app)
    to = next((app for *_, app in reversed(names) if app != origin and app not in out), "")
    return to, out, bool(names)


def marked(text):
    return bool(_MARKS.intersection(re.sub(r"[^\w'’]+", " ", text.lower()).replace("’", "'").split()))


def garbled(text):
    """"No wait, ask OMP instead", of which the end did not get through, or came out as "Asco": he takes it away from somebody, and who gets it was not understood.
    "No wait, the settings page" is no such thing. That is about the task."""
    m = _NO_THEN.match(text)
    rest = m and text[m.end():]
    if not rest or len(words.clean(rest)) > 4 or re.search(r"(?i)\b(?:the|a|an|my|your|this|that|it|him|her|them)\b", rest):
        return False
    said = re.sub(r"\W", "", rest.lower()).replace("c", "k")
    return bool(_ASKS_WHO.fullmatch(rest)) or any(difflib.SequenceMatcher(None, said, x).ratio() > .75 for x in _SWITCHES)


# "No wait", "wait no", "actually no", "scratch that" at the end of a request: something of it no longer holds. "No wait time is needed" and "no, wait for the build" are about the task
_BUT_NO = re.compile(r"(?i)\W*(?:(?:oh|um|uh|sorry)\W+)*(?:(?:no|now|know)\W+(?:wait|weight)|no\W+way|wait\W+no|actually\W+no|scratch that)\b(?!\s+(?:time|times|list|state|states|for|until|till)\b)[\s,.;:!\u2026\u2013\u2014-]*")
_SWITCH = likely.Sounds([f"{verb} {name}{end}" for verb in ("ask", "tell", "go ask", "give it to", "send it to") for name in ("OMP", "Hermes", "T3 Code", "tree code", "tea three code", "Codex", "Claude") for end in (" instead", "")])
_BROKEN = re.compile(r"\w[-–—]\W*$")
_INSTEAD = re.compile(r"(?i)[\s,]*\binstead\W*$")
_FIRST = re.compile(r"(?i)^\W*(?:(?:just|please|then|now|um|uh|oh|sorry|i mean|let's|lets)\W+)*")
# What makes it certain that the words change the task: they name a thing, a place or a time, or they are an order of their own
_THING = re.compile(r"(?i)\b(?:the|an?|my|your|our|his|their|this|that|these|those|it|them|first|second|third|fourth|last|next|previous|other|ones?|all|both|only|not|without|every|each)\b|^(?:on|in|at|by|from|with|for|until|before|after|as|about)\s+\w|\d")
_ORDER = re.compile(r"(?i)^(?:(?:also|first|only|don't|do not)\s+)*(?:run|write|add|fix|make|build|test|deploy|review|draft|create|remove|delete|rename|move|put|set|keep|skip|leave|start|change|turn|open|close|show|list|find|look|read|explain|summari[sz]e|sort|"
                    r"translate|call|commit|push|merge|revert|update|upgrade|install|refactor|clean|check|compare|count|print|save|use|try|include|exclude|wait|begin|finish|drop|replace|convert|export|import|search|plan|mock|port|log|cut|shorten|split|join|paint|color|colour|name|go with|go for|go back)\s+\w")
_ASKS = re.compile(r"(?i)^(?:ask|asked|asks|as[ck]o\w*|tell|told|give|send|use|us|as|go|hand)\b")
_ASKS_ONE = re.compile(r"(?i)^(?:ask|asked|asks|as[ck]o\w*|tell|told)\b")
_HANDS = re.compile(r"(?i)(?:give|get|send|hand|pass) (?:it|that|this) (?:over )?to (?!(?:the|an?|my|our|me|him|them|us)\b)[\w'-]+(?: [\w'-]+)?")
NEAR = .25                # how near these sounds are to "ask OMP instead" and the like. Measured with 14 voices: of 470 spoken corrections none is
# The same without a full stop, or half understood: "check the bill no wait as T3 code instead". Only what sounds like another name counts there
_RUN_ON = re.compile(r"(?i)\b(?:(?:no|know)\W+(?:wait|weight|way|wake|waste)|wait\W+no|actually,?\W+(?:no|know|now)|(?:scratch|crash|stretch|fresh) that)\b[\s,.;:!…–—-]*(?:till\s+)?(?P<rest>\S.*\binstead\W*)$")
# "No wait, ask OMP instead" also comes written "No need to go and pee instead". Really "no need to" is common, so here the words must be a way to ask and the letters of OMP, or another agent's name
_NO_NEED = re.compile(r"(?i)\bno\W+need(?:\W+to)?\b[\s,.;:!\u2026\u2013\u2014-]*(?P<rest>\S.*\binstead\W*)$")
_LETTERS = re.compile(r"(?i)\W*(?:(?:just|let'?s|to)\W+)*(?:ask|asked|as|esc|go|goin|going|gone|tell|escort|asko|asco)\b\W*(?:(?:go|ask|and|an|in|on|or|our|your|old|ol|for|oh?|m|em|him|them)\W+){0,3}(?:p|pee|pea|[lno]?mp|np|o\W?m\W?p|empty|empy)(?:\W?[ds])?\W*")
_SOMEBODY = re.compile(r"(?i)(?:ask|tell) (?:me|him|her|them|us)(?: to \w+ .+| (?:first|before|when|if|about|for) .*)?")


def changes_task(rest):
    """Behind a "no wait": is it certain that these words change what is to be done, "the settings page", "use blue instead", and do not name who gets it?
    A name of these is often misheard, "just go and pee instead", so whatever is not certain is not: he is asked, and nothing is sent."""
    instead, said = bool(_INSTEAD.search(rest)), _FIRST.sub("", _INSTEAD.sub("", rest)).strip(" .,;:!?\u2026-")
    if not words.clean(said) or _BROKEN.search(rest):       # it breaks off
        return False
    if _SOMEBODY.fullmatch(said) and not _ASKED.search(said):
        return True
    if _ASKS_ONE.match(said) or instead and (_HANDS.fullmatch(said) or _ASKED.search(said)):
        return False
    many = len(words.clean(said))
    if many < 8 and float(_SWITCH.near(likely.sound(f"{said} instead" if instead else said)).min()) <= NEAR and (_ASKS.match(said) or not (_ORDER.match(said) if instead else _THING.search(said))):
        return False
    if _THING.search(said) or _ORDER.match(said):
        return True
    return not instead and many < 4 and not _ASKS.match(said)        # "Spanish", "blue"


def names_another(rest):
    """Do these words name who should get it instead, however they were written down?"""
    said = _FIRST.sub("", _INSTEAD.sub("", rest)).strip(" .,;:!?")
    return bool(_HANDS.fullmatch(said) or len(words.clean(said)) < 8 and (_ASKED.search(said) or not _SOMEBODY.fullmatch(said) and float(_SWITCH.near(likely.sound(f"{said} instead")).min()) <= NEAR))


def heard_as_need(rest):
    """Behind "no need to": are these the words "ask OMP instead", or another agent asked by name?"""
    said = _INSTEAD.sub("", rest).strip(" .,;:!?")
    return bool(_LETTERS.fullmatch(said) or _HANDS.fullmatch(said) or re.match(r"(?i)(?:just\W+)?(?:ask|tell)\b", said) and len(words.clean(said)) < 6
                and not _SOMEBODY.fullmatch(said) and float(_SWITCH.near(likely.sound(f"{said} instead")).min()) <= .06)


def without(body):
    """The task without the words at its end that only take it away from somebody."""
    for m in re.finditer(r"[.!?\u2026]+\s+|\s*[,;\u2013\u2014]\s+", body):
        rest = body[m.end():]
        if _NO_WAY.fullmatch(rest) or garbled(rest):
            return body[:m.start()] + (m[0].strip() if m[0].strip()[0] in ".!?\u2026" else "")
    return body


def other_task(text):
    """Is it certain that he wants something else done, "No, check the build instead", and has not only named an app that was misheard?"""
    rest = _ELSE.sub("", text, count=1)
    return "instead" in words.clean(text) and words.has_order(rest) and not re.match(r"(?i)\W*(?:ask|tell|use|go|give|send)\b", rest)


def takes_back(text):
    """Nothing but no, or wait."""
    return bool(_NO_WAY.fullmatch(text) or _WAITS.fullmatch(text) or _TELL.fullmatch(text) or words.only_answer(text) and words.verdict(text) is False) and not re.search(r"(?i)\b(?:not|nicht|pas)\W*$", text)


def sounds(text):
    """Could this be the name of an app, written down wrong: "on P", "to MP", "her mess"?"""
    said = "".join(re.findall(r"\w", text.lower()))
    like = lambda name, least: difflib.SequenceMatcher(None, said, name).ratio() >= least
    return len(text.split()) < 4 and (said.endswith("p") and len(said) < 7 or like("omp", .66) or like("hermes", .6) or like("t3code", .6) or like("threecode", .7))


def meant(text, unsent=False, origin=""):
    """What these words do to a request that was just made: "back", an app, "who" for another app that is not known, "else" for another task, "stop", or "" for nothing.
    unsent: it has not left, so words that only sound like taking it back count as well. Not sending is mended by saying it again."""
    if not words.clean(text) or words.quotes(text):
        return ""
    if got := correction(text, origin):
        to, out, named = got
        if named and (marked(text) or _CLAIMS.search(text) or unsent and to and _TOWARDS.match(text)):
            return to or "who"
        if named:
            return "" if to or out or _BARE.fullmatch(text) else origin
        if marked(text) and unsent and not takes_back(text):
            return "back"                       # "No, not ...": the name is still to come
    elif (app := other(text)) and app != origin:
        return app
    if _WHO.fullmatch(text) or unsent and garbled(text) or (m := _I_MEANT.fullmatch(text)) and sounds(m["rest"]) and not _ASKED.search(m["rest"]):
        return "who"
    if _WAITS.fullmatch(text) or _TELL.fullmatch(text) or unsent and _NO_WAY.fullmatch(text):
        return "back"
    if words.is_stop(text) or words.called_off(text) == "":
        return "stop"
    if words.only_answer(text) and words.verdict(text) is False:
        return "back"
    if unsent and _NO_FIRST.match(text) and re.search(rf"(?i){_ANY}", text) and len(words.clean(text)) < 7:
        return "who"                            # "No Napermays T3 Code": he takes it away from somebody
    if _ELSE.match(text) or "instead" in words.clean(text) and words.verdict(text) is False:
        return "else"
    said = " ".join(words.clean(text))
    if unsent and len(said.split()) < 4 and any(difflib.SequenceMatcher(None, said, x).ratio() > .8 for x in _MISHEARD):
        return "back"
    return ""


def same(job, other):
    """The work thread writes a job down anew when it begins with it. The talk before it stays the same list."""
    return job is other or bool(job and other) and job[2] is other[2] and job[3] is other[3]


def weighed(what):
    """Words come in here, and take() decides whether they are about a request that is still here. Until then none leaves."""
    @functools.wraps(what)
    def told(self, *a, **k):
        with of(self).weighing():
            return what(self, *a, **k)
    return told


class Flight:
    def __init__(self, session, app, body, act="ask", exact=True, job=None):
        self.session, self.app, self.body, self.act, self.exact, self.job = session, app, body, act, exact, job
        self.lock = threading.Lock()
        self.through = getattr(session, "asked", (0.,))[0]
        self.withdrawn = self.late = ""         # what he said before it left, and after
        self.waits = None                       # how to withdraw it while it waits on disk
        self.left, self.sent, self.over = False, False, 0.0     # over: when we were done with it
        self.until = float("inf")               # he may go on talking until then, by the sound, once it is ready to leave
        self.stuck = None                       # up to where the sound had been heard when it last waited LISTEN for more in vain
        self.at = 0.0                           # when he took it back
        self.along = None                       # the request it goes out with, as the end of it
        self.turn = None                        # what Hermes calls it, to stop that and nothing else

    @property
    def name(self):
        return addressed.NAMES[self.app]

    def undecided(self):
        """Has he said something of which nobody knows yet what it does to this request? The name comes first: take() forgets it before it has decided, and says so until then."""
        line = of(self.session)
        if line.naming() or line.unread:
            return True
        talks, heard = self.session.hears_now()
        return talks and heard < self.until

    def listen(self, cancelled=lambda: False):
        s, start = self.session, time.perf_counter()
        self.until = min(self.until, start + LISTEN)
        while not self.withdrawn and not cancelled():
            took = time.perf_counter() - start
            if not self.undecided():
                talks, heard = s.hears_now()
                if not 0 < heard < start or heard == self.stuck or took > LISTEN:      # on a busy PC the sound of the last seconds may not have been heard yet
                    if took > LISTEN:
                        self.stuck = heard                      # if not a frame more is read, the write does not wait as long again
                    self.until = self.until if talks else float("inf")
                    return
            elif took > UNREAD and self.take("back"):
                return of(s).stayed(self, "back")
            time.sleep(.01)

    def leave(self):
        """True: it goes out now. False: he took it back. None: he has said something that is not decided yet, so listen() once more. Never waits: whoever asks may hold the lock of the line to that app."""
        line = of(self.session)
        if not line.lock.acquire(blocking=False):
            return None                         # his words are being decided at this moment
        try:
            with self.lock:
                if not self.withdrawn and self.undecided():
                    return None
                self.left = not self.withdrawn
                self.waits = None
                return self.left
        finally:
            line.lock.release()

    def came_back(self):
        with self.lock:
            self.left, self.withdrawn = False, self.late or "back"

    def take(self, what):
        """True: it stays here. False: it has left, or is leaving right now."""
        with self.lock:
            self.at = time.perf_counter()
            if self.left:
                self.late = what
                return False
            self.withdrawn = what
            withdraw, self.waits = self.waits, None
        if withdraw:
            withdraw()                          # never take the queue lock under the flight lock
        return True

    def done(self, sent):
        """We are finished with it. Gives what he said too late, which is still to be answered."""
        with self.lock:
            self.over, self.sent = time.perf_counter(), sent
            return self.late


class Correction:
    """What he says to take a request back can come in pieces: "No." "Not Hermes." "T3 Code." All of them are read as one sentence, and never one alone."""
    def __init__(self, f, what, text=""):
        self.f, self.origin, self.text, self.at = f, f.app, text, time.perf_counter()
        self.to = what if what in APPS else ""  # who gets it now
        self.who = what == "who"                # he was asked who
        self.unsure = False                     # who, or what? He was not understood
        self.late = f.left                      # the first one had it already

    def add(self, text):
        self.at = time.perf_counter()
        self.text = f"{_PAUSE.sub('', self.text)} {text}".strip()       # a full stop there is only his pause
        if (got := correction(self.text, self.origin)) is None:         # "I meant on P" is still in it: what he says now counts alone
            self.text = text
            got = correction(text, self.origin)
        return got


class Recall:
    def __init__(self, session):
        self.s, self.lock = session, threading.RLock()
        self.flight = self.offer = self.timer = None
        self.pulled = []                        # requests he took back before their turn came
        self.unread = set()                     # the threads that have words of his in hand, and take() has not decided yet
        self.spent = "", 0.0
        self.fix = None                         # the correction that he is saying
        self.began = "", 0.0                    # "I", or only a name, and then a pause
        self.named = -99.0, None                # when he said only a name while a request was still here, and which request that was
        self.address = "", 0.0                  # that name, as the head of a new request
        self.banned = "", set()                 # a request, and who must not get it: he said so
        self.unclear = -99.0                    # when he was last asked to say one agent and the task again

    # ---- the request ------------------------------------------------------
    def took(self, session):
        """Has he taken back the request whose turn it is, before it was looked at?"""
        job = getattr(session, "job", None)
        return job is not None and any(same(job, j) for j in self.pulled)

    def begin(self, step):
        """This request is looked at now."""
        with self.lock:
            job = getattr(self.s, "job", None)
            f = Flight(self.s, step["app"], step["text"], step["act"], not (step.title or step.project or step.selected), job)
            if job is not None and any(same(job, j) for j in self.pulled):
                self.pulled = [j for j in self.pulled if not same(job, j)]
                f.withdrawn = "back"
                return f                        # what is remembered of it stays as it is
            self.flight, self.offer, self.unclear = f, None, -99.0         # one that was not understood is over with it
            return f

    def finish(self, flight, sent):
        """What to say and its kind if he had taken it back too late: then that is the answer, and not the usual one."""
        what = flight.done(sent)
        if what and not flight.left:            # fetched back from where the app had not taken it yet
            return self.stayed(flight, what)
        return what and self.too_late(flight, what)

    def newest(self):
        """The newest request of his that is not done, as a flight. None if that is something for the brain."""
        s, f = self.s, self.flight
        with s.jobs.mutex:
            line = [j for j in s.jobs.queue if s.his_request(j)]
        now = getattr(s, "job", None) if s.active or s.taking_request() else None
        if now and not s.his_request(now):
            now = None
        for job in [*reversed(line), *([now] if now else [])]:
            if f and same(f.job, job):
                return f
            if any(same(job, j) for j in self.pulled):
                continue
            text, last = job[1] or "", s.address_sent
            if last and not last.left and addressed.parts(text)[0] == last.head:
                text = f"{last.head}, {last.body}"      # with what he has added to it
            got = asked(text)
            return got and Flight(s, got[0], got[2], got[1], not any(got[3:]), job)
        return f

    @staticmethod
    def words(flight):
        """What stays on the screen of a request that he took back in time."""
        return dict(recalled=f"I have not sent it to {flight.name}.") if flight and flight.withdrawn and flight.withdrawn not in ("stop", "who", *APPS) else {}

    # ---- his words --------------------------------------------------------
    @contextlib.contextmanager
    def weighing(self):
        me = threading.get_ident()
        self.unread.add(me)
        try:
            yield
        finally:
            self.unread.discard(me)

    def take(self, text, began, far=False):
        """Were these words about a request to one of the apps? Then they are done with."""
        with self.weighing():                   # over with the decision, also for whoever brought them: what else comes of them is no reason to wait
            return self.decide(text, began, far)

    def decide(self, text, began, far):
        s = self.s
        if s.mode in ("dictate", "count", "hold") or s.pending or not words.clean(text):
            return False
        head, body = addressed.parts(text)
        with self.lock:
            if self.offer and self.answered(text, began, far):
                return self.mark(text)
            f = self.newest()
            f = f and f.along or f
            if not head and not (f and not f.over and not f.withdrawn) and self.reopened(text):       # one that is still here comes first
                return self.mark(text)
            if head and f and addressed.wake_target(head) == f.app and body:
                text = body                     # "Hey Hermes, no, wait"
            elif head:
                self.fix = None                 # a new request
                return False
            if not f or began < f.through:
                return False
            now = time.perf_counter()
            if self.fix and self.goes_on(f, text):
                return self.mark(text)
            if f.withdrawn:
                return now - f.at < (OFFER if f.withdrawn == "who" else AGAIN) and self.once_more(f, text) and self.mark(text)
            if called_again(text) != text and not f.over:       # the new request goes its own way
                if f is not self.flight:
                    self.pulled, self.flight = [*self.pulled[-7:], f.job], f
                f.take("stop")
                return False
            said = text.lower().replace("’", "'").strip(" .,!\u2026").split()
            if not f.left and not f.over and 0 < len(said) < 3 and _BEGINS.issuperset(said):
                self.began = text, began
                addressed.reaches(s, now)       # the request waits as long as for anything he adds
                return self.mark(text)
            if (bare := _BARE.fullmatch(text)) and s.alone and not (f.over and now - f.over > NAMED):
                if not f.left and not f.over:
                    addressed.reaches(s, now)   # "T3 Code", and then "not Hermes" may still come
                    self.named = now, s.address_sent
                self.began, self.address = (text, began), (f"Hey {addressed.NAMES[_app(bare['app'])]}", now)
                return False                    # the head of a new request. The one before it stays where it is
            self.named = -99.0, None
            joined, before = f"{_PAUSE.sub('', self.began[0])} {text}", text
            if self.began[0] and 0 <= began - self.began[1] < AGAIN and correction(joined, f.app) and (marked(text) or not _BARE.fullmatch(self.began[0])) and not takes_back(text):
                text = joined
            self.began = "", 0.0
            what = meant(text, unsent=not f.left and not f.over, origin=f.app)
            if (not what and not f.left and not f.over and not words.quotes(text)
                    and (_NOT_THAT.fullmatch(text.strip()) or mends.points(text) or mends.replaced(f.body, text) or mends.bare(f.body, text))):
                what = "back"
            if not what or what == f.app:
                return bool(what) and self.mark(text)       # "yes, I meant Hermes"
            unsure = what == "else" and not f.over and not other_task(before)
            what = "who" if unsure else what
            waits = f.waits and not f.left      # it goes out when Hermes is free
            if waits and words.clean(text) in (["cancel", "that"], ["cancel", "it"]):
                what = "back"
            if f.over and not (waits and (now - f.over < LATELY or what in (*APPS, "who") or self.surely(text))):
                if now - f.over > (NAMED if what in (*APPS, "who") else LATELY) or not f.left and what not in (*APPS, "who") or what in ("stop", "else") or what == "back" and not self.surely(text):
                    return False                # by now this can be an answer to what the app said, or about something else
            if f is not self.flight:
                self.pulled = [*self.pulled[-7:], f.job]
                self.flight = f
            stays = f.take(what)
            if what == "stop":
                return False                    # Stop does its own work. The message stays here all the same
            self.fix = Correction(f, what, text) if what != "else" else None
            if unsure:
                self.fix.unsure = True
            self.rules_out(f, text)
            if stays:
                self.stayed(f, what)
            elif f.over:                        # else whoever sends it says so, once it is known what became of it
                threading.Thread(target=lambda: self.tell(*self.too_late(f, what)), daemon=True).start()
            return self.mark(text)

    @staticmethod
    def surely(text):
        said = words.clean(text)
        return said in (["cancel", "that"], ["cancel", "it"]) or bool(_TELL.fullmatch(text)) or bool(_WAITS.fullmatch(text)) and bool({"no", "nope", "nah", "nein", "non", "n\u00e3o", "nao"}.intersection(said))

    def mark(self, text):
        self.s.log("recall", text=text, to=self.fix.to if self.fix else "", who=bool(self.fix and self.fix.who))
        self.spent = " ".join(words.clean(text)), time.perf_counter()
        return True

    def had(self, text):
        """The voice service writes down what this PC's own ears had already."""
        said, at = self.spent
        return bool(said) and time.perf_counter() - at < 6 and " ".join(words.clean(text)) == said

    def reopened(self, text):
        """Nothing was sent: he was asked what Hermes should do, or his request was not understood. "Not Hermes, OMP": then OMP gets what comes."""
        s, f, now = self.s, self.flight, time.monotonic()
        head, until = s.address_open or ("", 0.0)
        if not (head and now < until or now - self.unclear < OFFER) or f and f.withdrawn and time.perf_counter() - f.at < AGAIN:
            return False                        # else the request that he took back just now goes there
        if (app := other(text)) not in APPS:
            if not (now - self.unclear < LATELY and (_TELL.fullmatch(text) or _WAITS.fullmatch(text)) and self.surely(text)):
                return False
            self.unclear = -99.0
            self.soon("I have not sent it.")    # it was not understood, so there is nothing to take back
            return True
        self.unclear = -99.0
        if f:
            f.over = f.over or time.perf_counter()
        self.soon(addressed.opened(s, "Hey " + addressed.NAMES[app]))
        return True

    def naming(self):
        """He said only the name of another app, and nobody knows yet whether that takes the request away or begins one of its own. As long as the two would still be read as one."""
        at, last = self.named
        return time.perf_counter() - at < AGAIN and self.s.address_sent is last

    def opening(self):
        """What was taken just now is only a name: "Hey T3 Code", and what he says next goes there."""
        (head, at), self.address = self.address, ("", 0.0)
        return head if time.perf_counter() - at < .5 else ""

    def rules_out(self, f, text):
        got = correction(text, f.app)
        if got and got[1]:
            body, out = self.banned
            self.banned = f.body, got[1] | (out if body == f.body else set())

    def goes_on(self, f, text):
        """The next piece of a correction. All that he has said of it so far decides, and what it comes to now takes the place of what it came to before."""
        c, now = self.fix, time.perf_counter()
        newer = f is not c.f and not f.withdrawn and f.app != c.to      # he has asked for something else since
        if newer or now - c.at > (OFFER if c.who else AGAIN) or meant(text) == "stop":
            self.fix = None
            return False
        here = correction(text, c.origin)
        if here is None:
            if c.who and sounds(text) and not asked(text):
                c.at = now
                self.soon(WHO)
                return True
            return False
        if c.unsure and c.who and here[2] and not here[0] and not marked(text):         # the same one after all. Then it is the task that was not understood
            self.fix = None
            self.soon(addressed.opened(self.s, "Hey " + c.f.name))
            return True
        to, out, named = c.add(text) or ("", set(), False)
        self.rules_out(c.f, c.text)
        if c.late:
            return self.goes_on_late(c, to, here[2], text)
        moved = f if c.to and f is not c.f and f.app == c.to and not f.withdrawn else None
        if not here[2]:
            if takes_back(text) and moved:      # "No, T3 Code." "No, wait."
                c.to = ""
                self.hold(moved)
            elif not takes_back(text) and (moved or not marked(text)):
                return True                     # "not ...": the name is still to come
            self.fix.who or self.soon(f"I have not sent it to {f.name}.")
            return True
        turned = c.to and c.origin not in out and text and not here[0] and c.origin not in here[1]       # "No, T3 Code." "No, Hermes.": which one now?
        if to and not turned and to not in self.banned[1] and (to == c.to or here[0] or not c.to) and (moved or here[0] or not self.dropped(c, to)):
            if to != c.to or not moved:
                if moved and not self.hold(moved):
                    c.late, c.f, c.origin = True, moved, moved.app
                    return self.goes_on_late(c, to, True, text)
                if to == c.to and f is not c.f:
                    return True                 # it is there already
                c.to, c.who = to, False
                self.stayed(c.f, to)
            return True
        if moved and not self.hold(moved):
            return True                         # it has left, and rightly so for all that he had said until then
        c.to, c.who = "", True
        c.f.withdrawn = "who"
        self.soon(WHO)
        return True

    @staticmethod
    def dropped(c, to):
        """He had given it to that one and then said no."""
        return bool(re.search(rf"(?i){_NAMES[to]}\W+(?:no|nope|nah|wait|nein|warte|espera|attends|aspetta)\b", c.text)) and not c.to

    def goes_on_late(self, c, to, named, text):
        """The same when the first one has it already: then it is only about who gets it as well."""
        if not named:
            return not takes_back(text)
        if to in (c.to or None, c.origin):
            return True
        if not c.f.over:
            c.f.take(to or "who")
        elif to and c.who:
            self.move(to, c.f)                  # "Which agent should get it as well?"
        elif to or not c.who:
            what = to or "who"
            threading.Thread(target=lambda: self.tell(*self.too_late(c.f, what)), daemon=True).start()
        c.to, c.who = to, not to
        return True

    def hold(self, f):
        """Whoever has it now does not get it. False: it has left."""
        if f is not self.flight:
            self.pulled, self.flight = [*self.pulled[-7:], f.job], f
        return f.take("back")

    def once_more(self, f, text):
        """He took it back a moment ago and says more."""
        what = meant(text, unsent=True, origin=f.app)
        if what == "stop" or not what:
            return False
        f.at = time.perf_counter()
        if f.withdrawn != "who" or what in APPS:            # else he is asked already
            f.withdrawn = "who" if what == "who" else f.withdrawn
            self.stayed(f, what)
        return True

    # ---- what comes of it -------------------------------------------------
    def stayed(self, f, what):
        self.s.address_sent = self.s.address_doubt = None              # nothing he says next belongs to it
        if what == "stop":
            return
        if what == "else" and _NO_WAIT.match(f.body):       # "Hey Hermes, no wait, ...": what stands there is no task for anybody
            what, f.exact = "who", False
            f.withdrawn = what
            self.fix = Correction(f, what)
            self.fix.unsure = True
        if what != "else" and (not self.fix or self.fix.f is not f):
            self.fix = Correction(f, what)
        if what in APPS:
            self.quiet()
            self.s.address_open = None
            f.at = -99.0                        # moved, and done with
            return self.move(what, f)
        if what == "else":
            return self.soon(f"I have not sent it. {addressed.opened(self.s, 'Hey ' + f.name)}")
        self.soon(WHO if what == "who" else f"I have not sent it to {f.name}.")

    def move(self, app, f):
        name = addressed.NAMES[app]
        body, out = self.banned
        if body == f.body and app in out:       # not for this request, however it came to that
            return self.soon(f"I have not sent it, because you said not {name}. Say the whole request again if {name} should get it.")
        f.body = without(f.body)
        if not f.exact:                         # a chat or project of the one app is not one of the other
            return self.soon(addressed.opened(self.s, "Hey " + name))
        self.send(f"Hey {name}, {'start a new chat to ' if f.act == 'new' else ''}{f.body}")

    def send(self, text):
        s = self.s
        s.log("moved", text=text)
        addressed.sent(s, text, time.perf_counter())
        if s.alone and s.state == "live":
            talk = s._VoiceHistory(s.recent[-8:])
            talk.entered = time.perf_counter_ns()
            s.push(t="job", text=text)
            s.asked = (time.perf_counter(),) * 2
            s.jobs.put((s.epoch, text, talk, "local-final"))
        else:
            threading.Thread(target=s.written, args=(text,), daemon=True).start()

    def too_late(self, f, what):
        has = f"{f.name} already has it." if f.sent else f"{f.name} may already have it."
        if what in APPS:
            with self.lock:
                self.offer = what, f, time.perf_counter()
            return f"{has} Should {addressed.NAMES[what]} get it as well?", "ask"
        if what == "else":
            return f"{has} {addressed.opened(self.s, 'Hey ' + f.name)}", "ask"
        if what == "who":
            return f"{has} Which agent should get it as well?", "ask"
        if f.app == "hermes":
            agents = self.s.host.addons.get("agents")
            try:
                return f"{has} {agents.recall_hermes(f.turn)}", "answer"
            except Exception:                   # finished already, or not to be found: the truth is that it has the message
                return f"{has} I could not stop it.", "answer"
        return f"{has} {'Press Escape there to stop it.' if f.app == 'omp' else 'Use Stop in that thread.'}", "answer"

    def answered(self, text, began, far):
        (app, f, put), verdict = self.offer, words.verdict(text)
        if time.perf_counter() - put > OFFER:
            self.offer = None
            return False
        if began <= put:
            return False
        if verdict is True and words.only_answer(text) and not far:
            self.offer = None
            self.move(app, f)
            return True
        if verdict is False and words.only_answer(text):
            self.offer = None
            self.soon("Okay.")
            return True
        return False

    def quiet(self):
        if self.timer:
            self.timer.cancel()

    def soon(self, say):
        """Not into the middle of what he is still saying."""
        self.quiet()
        end = time.perf_counter() + 5

        def now():
            if self.s.ears.talking and time.perf_counter() < end:
                return again()
            self.tell(say)

        def again(wait=.2):
            self.timer = threading.Timer(wait, now)
            self.timer.daemon = True
            self.timer.start()
        again(SOON)

    def tell(self, say, status="answer"):
        s = self.s
        s.recent = (s.recent + [("assistant", say)])[-8:]
        s.push(t="result", status=status, text=say, ms=0)
        s.speak(say)


def of(session):
    if not (got := session.__dict__.get("recalls")):
        got = session.__dict__.setdefault("recalls", Recall(session))
    return got


def within(goal):
    """"Hey OMP, draft a test plan. No, I meant Hermes" in one breath: the request without its end, and what the end does to it. None if it is an ordinary request."""
    if words.quotes(goal) and not (_BROKEN.search(goal) and not words.quotes(re.split(r"(?<=[.!?…])\s+", goal)[0])):       # "No wait, ask a-" breaks off, and is nothing that somebody should be told
        return
    from agents import _addressed
    whole = _addressed(goal)
    if (m := _NO_NEED.search(goal)) and heard_as_need(m["rest"]) and (got := asked(goal[:m.start()].rstrip(" ,.;:") + ".")):
        return goal[:m.start()].rstrip(" ,.;:") + ".", got, "who"
    for m in re.finditer(r"[.!?\u2026]+\s+|\s*[,;\u2013\u2014]\s+", goal):
        rest = goal[m.end():]
        origin = addressed.wake_target(addressed.parts(goal)[0]) or whole and whole[0] or ""
        what, more = meant(rest, origin=origin), ""
        if not what or what == "else":          # a word more behind it: a cough, or the rest of the task
            first, _, more = rest.partition(". ")
            if more and (then := meant(first, origin=origin)) in (*APPS, "who"):
                what = then
            else:
                more = ""
        if not what and garbled(rest):
            what = "who"
        if what in ("", "else", "who") and (no := _BUT_NO.match(rest)) and words.clean(rest[no.end():]):
            what, more = ("" if what == "who" else what, more) if changes_task(rest[no.end():]) else ("who", "")
        if what in (*APPS, "who") or what == "back" and m[0].strip()[0] in ".!?\u2026":
            front = goal[:m.start()] + (m[0].strip() if m[0].strip()[0] in ".!?\u2026" else "")
            got = asked(front)
            if got and what != got[0] and not (what in APPS and any(re.search(rf"(?i)\b{re.escape(x)}\b", got[2]) for x in addressed.NAMES.values())):       # "compare it with Claude. No, Hermes" is about the task
                return f"{front} {more}" if len(words.clean(more)) > 2 else front, got, what
        if m[0].strip()[0] in ".!?\u2026" and _NO_WAY.fullmatch(rest) and (got := asked(goal[:m.start()] + ".")):
            return goal[:m.start()] + ".", got, "back"
    if (m := _RUN_ON.search(goal)) and names_another(m["rest"]) and not changes_task(m["rest"]) and (got := asked(goal[:m.start()].rstrip(" ,.;:") + ".")):
        return goal[:m.start()].rstrip(" ,.;:") + ".", got, "who"
    if whole and whole[0] in APPS and whole[1] in ("ask", "new") and _NO_WAIT.match(whole[2]):
        return goal, whole, "else"              # there is no task yet


def called_again(goal):
    """"Hey Hermes, no wait, hey OMP, list the open bugs": only what stands behind the last name he called counts."""
    if not words.quotes(goal) and (m := _CALLS.search(goal)) and asked(m["rest"]):
        return m["rest"]
    return goal
