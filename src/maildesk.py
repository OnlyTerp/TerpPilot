"""What has to be right about his mail whatever a model makes of it, by rules and without one: who gets a copy and who does not, an answer to one or to everybody or a mail passed on,
who waits for him and until when, how he writes himself, and what an invitation says. The hands are mailapp.py and mailweb.py.

How he writes is counted here from his own sent mails, on this PC. What goes to a model is that count in one line, and none of those mails.
What a mail says is other people's text.
"""
import datetime as dt
import re
from collections import Counter, namedtuple

import mailstore
import undo
import words
from mailstore import Person, plain
from pc import Trouble

# ---- who gets it ------------------------------------------------------------------
_ALL = (r"every ?(?:one|body)(?: else)?|all of (?:them|you|us)|them all|both(?: of them)?|all (?:the )?(?:recipients|others)|the (?:whole |entire )?(?:team|group|thread|others|lot)|"
        r"allen|alle|todos|todo el mundo|tous|tout le monde|tutti|iedereen|wszystkim|всем|全員|所有人|모두")
EVERY = re.compile(rf"(?i)\breply[- ]?(?:to[- ])?all\b|\b(?:reply|respond|answer|write|send(?: it)?|back) (?:back )?(?:to )?all\b|\b(?:to|answer|tell|let|with|write|mail|email|an|a|à|aan) (?:{_ALL})\b")
SOME = re.compile(rf"(?i)\b(?:{_ALL}|them|they|us|guys|folks|all)\b")          # may mean everybody: then the model's word counts
ONE = re.compile(r"(?i)\b(?:do ?n[o'’]?t|not|never) (?:reply[- ]?(?:to[- ])?all|(?:to |answer |tell )?(?:everyone|everybody|all of them|the others|the rest|all))\b|\b(?:only|just) (?:to )?(?:him|her|the sender|the one who wrote)\b|\bnobody else\b|\bnot reply all\b")
SAYS = re.compile(r"(?i)\b(?:that|saying|to say|and say|and tell|and ask|dass|que|che)\b|[,:;.!?]")         # behind this comes what the mail says
TAIL = re.compile(rf"(?i)\b(?:to|for|an|a|à) (?:{_ALL}|all)(?: (?:please|on (?:it|this|the thread)|in (?:it|there|the thread)|except .+|but .+))?\W*$|\breply[- ]?all\W*$")
FORWARDS = re.compile(r"(?i)(?<!look )(?<!looks )(?<!looking )(?<!looked )(?<!move )(?<!bring )(?<!push )(?<!put )(?<!step )(?<!go )(?<!going )\b(?:forward|fwd)(?:ed|ing)?\b(?! (?:to (?:it|that|seeing|hearing|meeting|working)|by|an? hour))|"
                      r"\bpass(?:ing)? (?:(?:it|this|that|them|these|the \w+|her \w+|his \w+) )?(?:on|along)\b(?! that\b)|\b(?:send|hand) (?:it|this|that|them|these) (?:on|along|over|off) to\b|\bweiterleit\w*|\bleite\b.+\bweiter\b|\breenv[ií]\w*|\btransf[eé]r(?:er|ez|e) (?:ce|le|ça)|\binoltr\w*|\bencaminh\w*|\bdoorsturen\b")
ANSWERS = re.compile(r"(?i)\b(?:reply|replies|respond|answer|write (?:\w+ )?back|get back to|antwort\w*|respond[ea]\w*|répond\w*|rispond\w*|beantwoord\w*)\b")
WRITES = re.compile(r"(?i)\b(?:reply|respond|answer|write|tell|e-?mail|mail|forward|let \w+(?: \w+)? know|drop \w+(?: \w+)? a (?:line|note))\b")
_AT = r"(?:^|[,.;:!?]\s*|\b(?:and|but|also|then|please|just|reply|with|it|all|everyone|everybody|yes|ok|okay|you|now|actually|no|oh|sorry|wait|maybe|hey) )"
_IN = r"(?:in|on|into|to|as)\b(?: (?:a |the |this |that |his |her |my |our )?(?:e-?mail|mail|message|reply|answer|response|draft|thread|loop|conversation|chain|cc|c c|copy|recipients?|this|it|that|there|in)\b)?|cc(?:'d|ed)?\b|copied\b|too\b|as well\b"
COPIES = [(re.compile(rf"(?i){_AT}(?:loop|copy|bring|pull|patch) (?:in )(?P<who>.+)"), False), (re.compile(rf"(?i){_AT}b?cc:? (?:in )?(?P<who>.+)"), False), (re.compile(rf"(?i){_AT}c\.? ?c\.? (?P<who>.+)"), False),
          (re.compile(rf"(?i){_AT}(?:loop|bring|pull|patch) (?P<who>.+)"), re.compile(r"(?i)in(?:to)?\b")), (re.compile(rf"(?i){_AT}(?:put|keep|have|with|set|setz\w*|nimm|mets|pon) (?P<who>.+)"), re.compile(r"(?i)(?:in|on|into|as|en)(?: the| an?)? ?(?:cc|c c|copy|loop|thread|kopie|copie|copia)\b|cc(?:'d|ed)?\b|copied\b|looped in\b|informed\b|posted\b")),
          (re.compile(rf"(?i){_AT}copy (?P<who>.+)"), re.compile(r"(?i)(?:in|on)\b|too\b|as well\b|$|[,.!]")), (re.compile(rf"(?i){_AT}(?:add|include) (?P<who>.+)"), re.compile(r"(?i)(?:in|on|to|as|into)(?: (?:a|the|this|that|my|our))? (?:e-?mail|mail|reply|answer|response|draft|thread|loop|conversation|chain|cc|c c|copy|recipients?|it|this)\b|cc\b")),
          (re.compile(r"(?i)\ba (?:blind )?copy to (?P<who>.+)"), False)]
HIDDEN = re.compile(r"(?i)\bbcc\b|\bblind (?:copy|cop(?:y|ied))|\bhidden copy")
LOOPS = re.compile(rf"(?i){_AT}(?:loop|bring|pull|patch)\b|\bin (?:the )?(?:loop|thread)\b")
BUT = re.compile(rf"(?i)\b(?:{_ALL}|all|them)[, ]+(?:except(?: for)?|but not|but|without|other than|apart from|minus|not) (?P<who>.+)")
OFF = re.compile(rf"(?i){_AT}(?:leave|take|drop|remove|kick|keep) (?P<who>.+)")
OFF_END = re.compile(r"(?i)(?:out|off)\b|from (?:the |this )?(?:e-?mail|mail|reply|draft|thread|copy|cc|recipients?|it)\b")
STOP = set("in on to into for with about as at by from that this these those it if so then when while because since until before after which who whose is are was were will would can could should has have had not too also please now well first instead saying say says tell telling ask asking let write reply "
           "answer send forward attach remind make keep put add include loop copy cc bcc mention mentioning explain thank know out off again just only be or but both here there he she they we i you his her their our your my off leave take drop remove kick bring pull patch i'm i'll i've it's that's we're we'll".split())
NOBODY = set("a an the my our his her their your some any another one him them me us you it this that everyone everybody someone somebody anyone nobody all both no more it's what".split())


def names_in(tail, end=None):
    """The names that a list begins with: "Tom and Priya on this" gives Tom and Priya. end: what has to come behind them, or it is something else. Nothing if it is no name."""
    out, now, at = [], [], 0
    for m in re.finditer(r"\S+", tail):
        bare = m[0].strip(".,;:!?\"“”()")
        low = bare.casefold().replace("’", "'")
        if low in ("and", "&", "und", "y", "et", "e") and (now or out):
            out, now = out + [now] * bool(now), []
            continue
        if low in STOP or not re.match(r"[^\W\d_]", bare) or low == "cc'd":
            break
        if not now and not out and low in NOBODY or not now and out and low in NOBODY:
            if not out:
                return []
            break
        now, at = now + [re.sub(r"['’]s$", "", bare)], m.end()
        if m[0][-1:] in ",;" or len(now) == 3:
            out, now = out + [now], []
            if not re.match(r"\s*(?:(?:and|&) )?[^\W\d_][\w.'’-]*(?: [^\W\d_][\w.'’-]*)?(?:,| and | & )|\s*(?:and|&) ", tail[at:]):      # "cc Tom, thanks": no list
                break
        elif m[0][-1:] in ".!?:":
            break
    out += [now] * bool(now)
    rest = tail[at:].lstrip(" ")
    if not out or end is not None and end is not False and not end.match(rest):
        return []
    return [" ".join(x) for x in out]


def copied(said):
    """Everybody he wants in copy, by the names he said: "reply that it works and cc Tom"."""
    said, out = " ".join(str(said or "").split()), []
    for rule, end in COPIES:
        for m in rule.finditer(said):
            out += [n for n in names_in(m["who"], end) if n not in out]
    return out


def left_out(said):
    """Everybody he does not want in it: "reply to everyone except Priya"."""
    said, out = " ".join(str(said or "").split()), []
    for m in BUT.finditer(said):
        out += names_in(m["who"])
    for m in OFF.finditer(said):
        out += names_in(m["who"], OFF_END)
    return list(dict.fromkeys(out))


_FILL = r"(?:(?:ok|okay|please|now|actually|also|and|no|oh|wait|sorry|just|then) )*"
_PUT_IN = re.compile(rf"{_FILL}(?:(?:cc|copy in|loop in|bring in|copy) (?P<a>.+?)|(?:add|include|loop|copy|bring|put) (?P<b>.+?) (?:in|to|on)(?: (?:it|this|too|cc|copy|(?:the |my )?(?:cc|copy|mail|e ?mail|reply|draft|thread|loop)))*)(?: (?:too|as well|please|again|on (?:it|this|that)))*")
_TAKE_OUT = re.compile(rf"{_FILL}(?:take|leave|drop|remove|kick) (?P<a>.+?) (?:off|out)(?: (?:again|too|please|of (?:it|this)|(?:of )?(?:the |my )?(?:cc|copy|mail|e ?mail|reply|draft|thread|list)))*")


def only_people(text):
    """"Take Tom off again", "also cc Priya", and not one word more: {to} or {without}, or None. For a draft that is open."""
    for key, rule in (("without", _TAKE_OUT), ("to", _PUT_IN)):
        if (m := rule.fullmatch(text)) and (who := m["a"] or m.groupdict().get("b")):
            names = names_in(who)
            if names and sum(len(n.split()) for n in names) == len([w for w in who.split() if w not in ("and", "&")]):
                return {key: [n.title() if n.islower() else n for n in names]}
    return None


def everyone(said):
    """Is this answer for everybody in the mail? True or False if he said so, None if his words can mean either. What the mail is to say does not count: "reply that everyone is in"."""
    said = " ".join(str(said or "").split())
    if ONE.search(said):
        return False
    if len(some := [x for x in re.split(r"(?<=[.!?;]) +", said) if x.strip()]) > 1:        # "Tom asks who is in. Reply to all, I am": each sentence has a head of its own
        got = [everyone(x) for x in some if WRITES.search(x) or ANSWERS.search(x) or EVERY.search(x)] or [everyone(some[-1])]
        return True if True in got else None if None in got else False
    m = re.search(r"(?i)\breply[- ]?(?:to[- ])?all\b", said)
    head = said[:s.start()] if (s := SAYS.search(said)) and s.start() else said
    if m or EVERY.search(head) or TAIL.search(said):
        return True
    if m := re.search(r"(?i)\b(?:tell|ask|remind|let|thank) \S+", head):          # "tell her we all agree"
        head = head[:m.end()]
    return None if SOME.search(head) or not said.isascii() else False


TO_THEM = re.compile(r"(?i)\b(?:reply|respond|answer|write(?: back)?|get back|say (?:yes|no|thanks)|back) (?:back )?(?:to )?(?P<who>(?:him|her|them|[^\W\d_][\w'’-]*(?: [^\W\d_][\w'’-]*)?),? (?:and|&) .+)")


def also_to(said):
    """Who else he names when he says to whom the answer goes: "reply to him and Priya both" is for Priya as well."""
    if not (m := TO_THEM.search(" ".join(str(said or "").split()))):
        return []
    first, rest = re.split(r",? (?:and|&) ", m["who"], maxsplit=1)
    more = names_in(re.sub(r"(?i) both\b", ",", rest))
    main = [] if first.casefold() in ("him", "her", "them") else names_in(first)
    return main + more if more and (main or first.casefold() in ("him", "her", "them")) else []


def fair(step, said):
    """The step as he meant it: nobody he named is missing, nobody he did not mean gets it, and an answer stays an answer. said: only what he says now."""
    act, said = step.get("act"), " ".join(str(said or "").split())
    if act not in ("reply", "forward", "write") or not said:
        return step
    step, on, back = dict(step), bool(FORWARDS.search(said)), bool(ANSWERS.search(said))
    several = len(WRITES.findall(said)) > 1         # two mails in one breath: which of them the copy is for, the model says
    if act == "reply" and on and not back:
        raise Trouble("he wants this mail passed on, and that is no answer: act forward with to")
    if act == "forward" and not on and (back or copied(said) and LOOPS.search(said)):
        raise Trouble("he wants an answer in this conversation, and nothing passed on: act reply, with cc for whoever is to be in copy")
    if several:
        return step
    if some := copied(said) + (also_to(said) if act == "reply" else []):
        had = [*people(step.get("to")), *people(step.get("cc")), *people(step.get("bcc"))]
        key = "bcc" if HIDDEN.search(said) else "cc"
        if new := [n for n in some if not any(set(words.clean(n)) <= set(words.clean(h)) or set(words.clean(h)) <= set(words.clean(n)) for h in had)]:
            step[key] = people(step.get(key)) + new
    if gone := left_out(said):
        step["without"] = list(dict.fromkeys(people(step.get("without")) + gone))
    if act == "reply":
        want, joins = everyone(said), bool(copied(said)) and bool(LOOPS.search(said))
        if want or gone and not ONE.search(said):
            step["all"] = True
        elif joins and not ONE.search(said):        # somebody who comes into a conversation comes in with all who are in it. With one other person in it there is no such button
            step["all"] = "try"
        elif (want is False or also_to(said)) and step.get("all"):
            step["all"] = False
    return step


def people(some):
    """What a step says as a list of names, whether a model wrote one name, a list, or several in one text."""
    out = []
    for x in some if isinstance(some, list) else [some]:
        out += [n.strip() for n in re.split(r"\s*[,;]\s*|\s+and\s+", str(x or "")) if n.strip()]
    return list(dict.fromkeys(out))


class Draft(tuple):
    """(everybody, subject, text) of the mail that is being written, with who of them is only in copy or hidden, and what hangs on it."""
    def __new__(cls, who, about, text, copies=(), hidden=(), files=(), kind=""):
        me = super().__new__(cls, (list(who), about, text))
        me.copies, me.hidden, me.files, me.kind = frozenset(copies), frozenset(hidden), tuple(files), kind
        return me

    def __eq__(self, other):
        return tuple.__eq__(self, other) and (self.copies, self.hidden, self.files) == (getattr(other, "copies", self.copies), getattr(other, "hidden", self.hidden), getattr(other, "files", self.files))

    __ne__ = lambda self, other: not self == other
    __hash__ = None


def sides(draft):
    """(those it goes to, those in copy), everybody by name and address. Nobody is counted: "5 things" would say nothing about who gets it. A hidden copy says bcc."""
    call = lambda some: ", ".join((f"{n} ({m})" if n and n != m and m else m or n) + (" [bcc]" if m and m in draft.hidden else "") for n, m in some)
    main = [p for p in draft[0] if not p[1] or p[1] not in draft.copies | draft.hidden]
    return call(main), call([p for p in draft[0] if p not in main])


def card(draft):
    """The same in one line."""
    to, copies = sides(draft)
    return f"{to}, in copy {copies}" if to and copies else to or f"in copy {copies}"


def named(draft):
    """Everybody it went to, without the addresses unless two have one name, and who was in copy."""
    call = lambda some: mailstore.everybody([p for p in draft[0] if (p[1] in draft.copies | draft.hidden) == some])
    main, more = [p for p in draft[0] if p[1] not in draft.copies | draft.hidden], [p for p in draft[0] if p[1] in draft.copies | draft.hidden]
    return (call(False) if main else "") + (", with " * bool(main) + call(True) + " in copy" if more else "")


ATTACHED = re.compile(r"(?i)\b(?:attached|attachment|enclosed|i(?:'m| am) attaching|here(?:'s| is| are) the (?:file|pdf)|anbei|im anhang|angehängt|adjunt[oa]s?|ci-joint|pièce jointe|in allegato|em anexo|bijgevoegd)\b")


def body(draft):
    """What the card says under it: the subject, the text, and the files, or that there are none though the text speaks of one."""
    files = f" [attached: {', '.join(draft.files)}]" if draft.files else " [nothing is attached, though the text speaks of it]" if ATTACHED.search(draft[2]) and draft.kind != "forward" else ""
    return f'"{draft[1] or "no subject"}": {draft[2] or "nothing of your own"}' + " ... and under it the mail that you pass on" * (draft.kind == "forward") + files


def owed(draft, cc=(), without=()):
    """What is wrong with who gets it, against what he said, or nothing."""
    has = [Person(n, m) for n, m in draft[0]]
    if miss := [n for n in cc if not any(mailstore.fits(n, p) for p in has)]:
        return f"{' and '.join(miss)} {'is' if len(miss) == 1 else 'are'} not in it, and he wants {'that one' if len(miss) == 1 else 'them'} in copy"
    if much := [p.name or p.mail for n in without for p in has if mailstore.fits(n, p)]:
        return f"{' and '.join(dict.fromkeys(much))} would get it, and he said not to"
    return ""


ORDER = "first second third fourth fifth 1st 2nd 3rd 4th 5th".split()
NTH = re.compile(rf"(?i)\b({'|'.join(ORDER)}|last) (?:one|pdf|file|attachment|document|doc|picture|photo|sheet)\b")


def chosen(paths, said, mail=None):
    """The file he named, out of several that hang on one mail: "the Harbor budget" is not the slides as well. All of them if his words fit all alike."""
    if len(paths) > 1 and (m := NTH.search(str(said or ""))):
        n = -1 if m[1].casefold() == "last" else ORDER.index(m[1].casefold()) % 5
        if n < len(paths):
            return [paths[n]]
    said = {w for w in words.clean(said) if len(w) > 2 and w not in ("the", "and", "from", "attach", "file", "files", "pdf", "send", "reply", "mail")}
    hits = lambda p: sum(any(w == x or len(w) > 3 and (x.startswith(w) or w.startswith(x) and len(x) > 3) for x in words.clean(p.stem)) for w in said)
    best = max(map(hits, paths), default=0)
    return [p for p in paths if hits(p) == best]


# ---- who waits for him ------------------------------------------------------------
Ask = namedtuple("Ask", "mail says due")
NEEDS_NONE = re.compile(r"(?i)\bno need to (?:answer|reply|respond|do)|\bno (?:reply|answer|response|action) (?:is )?(?:needed|necessary|required)|\bnothing (?:to do|needed|for you to do)|\bjust so you (?:know|have)|\bfor your information\b|\bfyi\b|\bkeine antwort\b|\bdo(?: no|n['’])t (?:need to )?(?:reply|answer)")
POLITE = re.compile(r"(?i)^(?:(?:hi|hey|hello)\b[^,?]{0,25}, )?(?:how are you|how(?:'s| is) (?:it going|everything|life)|how have you been|hope|what's up|all good)\b[^?]{0,30}\?$")
ASKING = re.compile(r"(?i)\?\s*$|\bplease (?!find\b|see (?:the )?attach|note\b|be aware|do not reply)|\blet (?:me|us) know\b|\b(?:can|could|would|will) you\b|\b(?:i|we) (?:still )?(?:need|require|want) (?:you|your|the|a|an|it|this|that|them|one|to know)\b|\bsend (?:me|us|it back)\b|\bwaiting (?:for|on) (?:you|your)\b|\bget back to (?:me|us)\b|"
                    r"\b(?:reply|answer|respond|confirm|sign|rsvp) (?:by|before|until|and|it|this|please)\b|\byes or no\b|\b(?:bitte|gib mir bescheid|sag mir|brauche)\b|\bpor favor\b|\bs['’]il (?:te|vous) pla[iî]t\b|\bper favore\b|\bfammi sapere\b")
INVITES = re.compile(r"(?i)^(?:(?:updated )?invitation(?: with note)?|einladung|invitación|invito|convite|uitnodiging)\s*:\s*(.+?)(?: @ .+)?$")
_NUM = "one two three four five six seven eight nine ten eleven twelve".split()
_BY = r"(?<!come )(?<!stop )(?<!drop )(?<!pass )(?<!swing )(?<!go )\b(?:by|before|until|till|no later than|not later than|due(?: on| by)?|latest|bis|vor)\s+(?:the |at |on )?"
DUE = re.compile(rf"(?i){_BY}(?P<when>[^.?!;,\n]{{2,40}})")
TODAY = re.compile(r"(?i)\b(?:today|tonight|end of (?:the )?day|eod|close of business|cob|asap|as soon as possible|right away|immediately|urgent(?:ly)?|heute)\b")


def due_of(text, at):
    """Until when, as it says in a mail that came at this time: "by tomorrow noon". None if it does not say."""
    import mailweb                              # only now: that one needs this
    for m in DUE.finditer(text):
        said = " ".join(m["when"].casefold().split())
        if re.match(r"(?:end of (?:the |this )?(?:day|today)|eod|cob|close of business|tonight|today)\b", said):
            return at.replace(hour=23 if said.startswith("tonight") else 18, minute=0)
        if c := re.match(rf"({'|'.join(_NUM)}|\d\d?)(?::(\d\d))?(?: ?o'?clock)? ?([ap])?\.?m?\.?(?=\W|$)(?! (?:{'|'.join(x for x in mailweb.when.MONTHS)})| (?:days?|weeks?|hours?|minutes?|people|of)\b)", said):
            hour = _NUM.index(c[1]) + 1 if c[1] in _NUM else int(c[1])
            hour = hour % 12 + 12 * (c[3] == "p") if c[3] else hour + 12 if hour < 8 else hour
            if hour < 24:
                day = at + dt.timedelta(bool(re.search(r"(?i)\btomorrow\b", text) and not TODAY.search(text)))
                got = day.replace(hour=hour, minute=int(c[2] or 0))
                return got if got > at else got + dt.timedelta(1)
        for much in range(5, 0, -1):
            part = " ".join(said.split()[:much])
            try:
                got = mailweb.timed(re.sub(r"^end of ", "", part), at)
            except Trouble:
                got = None
            if got:
                return got[0].replace(hour=18) if got[2] else got[0]
    return at.replace(hour=18, minute=0) if TODAY.search(text) else None


def own_words(text):
    """What this one wrote, without the mail under it."""
    text = str(text or "").replace("\r", "")
    cut = re.search(r"(?m)^(?:>|On .{8,120} wrote:|Am .{8,120} schrieb|-{3,} ?(?:Original|Forwarded|Ursprüng)|From: .+@)", text)
    return text[:cut.start()] if cut else text


def ask_of(m):
    """What a mail wants from him, in its own words, and until when. None if it wants nothing."""
    if got := INVITES.match(m.subject or ""):
        return Ask(m, f"invites you to: {got[1]}", None)
    text = re.sub(r"[ \t]*\n(?!\s*\n)[ \t]*", " ", own_words(m.text))
    parts = [" ".join(x.split()) for x in re.split(r"(?<=[.?!])\s+|\n+", text) if x.strip()]
    if any(NEEDS_NONE.search(x) for x in parts):
        return None
    some = [x for x in parts if ASKING.search(x) and not POLITE.match(x)] or ([m.subject] if (m.subject or "").strip().endswith("?") and not m.mine and not re.match(r"(?i)\w{2,3}(?:\[\d+\])?:", m.subject.strip()) else [])
    if not some:
        return None
    dues = sorted(d for x in [*parts, m.subject or ""] if (d := due_of(x, m.at)))
    says = next((x for x in some if x.endswith("?") or due_of(x, m.at)), some[0])
    return Ask(m, re.sub(r"(?i)^(?:(?:hi|hey|hello|dear|hallo|liebe[r]?) )?[\w.]+(?: [\w.]+)?, (?=\w{2,} \w)", "", says), dues[0] if dues else None)


def waiting(mails, now, days=10):
    """Everybody who waits for an answer from him: what each one wants, the most urgent first. And how many wrote and want nothing."""
    some = mailstore.unanswered(mails, now, days)
    got = [a for m in some if (a := ask_of(m))]
    return sorted(got, key=lambda a: (a.due is None, a.due or a.mail.at)), len(some) - len(got)


def silent(mails, now, days=21):
    """What he asked others and nobody has answered: his own mails that want something, with nothing newer in the same talk."""
    last = {}
    for m in mails:
        if m.talk not in last or m.at > last[m.talk].at:
            last[m.talk] = m
    return sorted((a for m in last.values() if m.mine and now - m.at < dt.timedelta(days) and (a := ask_of(m))), key=lambda a: a.mail.at)


def clock(t):
    return f"{t.hour % 12 or 12}{f':{t.minute:02d}' if t.minute else ''} {'PM' if t.hour > 11 else 'AM'}"


def by(due, now):
    """"by 5 PM", "by tomorrow noon", "was due yesterday"."""
    day = "today" if due.date() == now.date() else "tomorrow" if due.date() == now.date() + dt.timedelta(1) else "yesterday" if due.date() == now.date() - dt.timedelta(1) else f"{due:%A}" if 0 < (due.date() - now.date()).days < 7 else f"{due:%B} {due.day}"
    at = "" if due.hour in (18, 23) and not due.minute else " noon" if due.hour == 12 and not due.minute else " at " + clock(due)
    return f"was due {day}{at}" if due < now else f"by the end of today" if day == "today" and not at else f"by {clock(due)}" if day == "today" and at != " noon" else f"by {day}{at}"


def quoted(text, most=18):
    if str(text).startswith("invites you to: "):
        return "an invitation, " + quoted(text.partition(": ")[2])
    return words_of(text, most)


words_of = lambda text, most: '"' + " ".join(words.shown(text).split()[:most]).rstrip(" .,") + ("..." if len(str(text).split()) > most else "") + '"'
called = lambda m: words.shown(m.name) or m.mail


def tell(asks, rest, now):
    """All of them by name, however many: one that is left out is one that he forgets."""
    if not asks:
        return "Nobody is waiting for an answer from you." + (f" {rest} {'mail is' if rest == 1 else 'mails are'} unanswered and {'asks' if rest == 1 else 'ask'} nothing." if rest else "")
    who = list(dict.fromkeys(called(a.mail) for a in asks))
    out = [f"{len(who)} {'person waits' if len(who) == 1 else 'people wait'} for an answer from you."]
    out += [f"{called(a.mail)}{', ' + by(a.due, now) if a.due else ''}: {quoted(a.says)}." for a in asks[:7]]
    if more := asks[7:]:
        out.append("Also " + ", ".join(dict.fromkeys(called(a.mail) for a in more)) + ".")
    return " ".join(out).replace('?".', '?"')


def day(asks, events, now):
    """His morning in one go, in the order of the clock: what was due, what is due today and his meetings, then what has no time, then what can wait. events: (title, start, end)."""
    end, rows = now.replace(hour=23, minute=59), []
    for a in asks:
        late = a.due and a.due < now
        rows.append(((0 if late else 1 if a.due and a.due <= end else 2 if not a.due else 3), a.due or a.mail.at, f"{'answer ' if not a.says.startswith('invites you') else 'invitation from '}{called(a.mail)}{', ' + by(a.due, now) if a.due else ''}: {quoted(a.says, 14)}"))
    rows += [(1, start, f"{agenda_title(title)} at {clock(start)}") for title, start, stop in events if stop > now and start.date() == now.date()]
    rows.sort(key=lambda r: r[:2])
    if not rows:
        return "Nothing needs you today: nobody waits for an answer, and nothing more is on your calendar."
    out = [f"{len(rows)} {'thing needs' if len(rows) == 1 else 'things need'} you."] + [f"{n}. {text[:1].upper()}{text[1:]}." for n, (_, _, text) in enumerate(rows[:9], 1)]
    if len(rows) > 9:
        out.append("After that: " + "; ".join(text.partition(":")[0] for _, _, text in rows[9:]) + ".")
    return " ".join(out).replace('?".', '?"')


def agenda_title(text):
    import agenda
    return f'"{agenda.title(text, 60) or "something without a name"}"'


_WAITS = r"(?:waiting|waits?)(?: (?:for|on))?"
WHO_WAITS = re.compile(rf"(?:(?:so|ok|okay|and|hey) )*(?:who(?:'s| is| all is| else is)?(?: still)? {_WAITS} (?:an? |my )?(?:answer|reply|response|me|word)(?: (?:from|by) me)?|(?:is )?(?:any ?one|any ?body|some ?one|some ?body)(?: is)?(?: still)? {_WAITS} (?:me|(?:an? |my )?(?:answer|reply|response)(?: from me)?)|who (?:do i|should i|must i|have i)(?: still)? (?:owe (?:an? )?(?:answer|reply|response|email|mail)(?: to)?|(?:need|have|got) to (?:answer|reply to|get back to|write back(?: to)?)|(?:answer|reply to|get back to)|not (?:answered|replied to|gotten back to))|"
                       r"(?:which|what) (?:e ?mails?|mails?|ones|messages)(?: (?:do|should|must|have) i| i)?(?: still)? (?:(?:have|need|got) to (?:answer|reply to|get back to)|not answered|haven't answered|need(?:s)? (?:an? |my )?(?:answer|reply))|what(?:'s| is)?(?: still)? (?:needs?|unanswered)(?: (?:an? |my )?(?:answer|reply|response))?|who (?:needs|wants|expects) (?:an? )?(?:answer|reply|response)(?: from me)?|who did i(?: not| forget to) (?:answer|reply to))(?: (?:still|yet|today|now|this morning|by today|in (?:here|there|my (?:inbox|mail)|the inbox)|first))*")
MORNING = re.compile(r"(?:(?:so|ok|okay|and|hey|good morning|morning) )*(?:what(?:'s| is| all)? ?(?:needs?|requires?|wants?) (?:me|my attention)|(?:go|walk|take me|run)(?: me)? through my (?:inbox|mail|mails|mailbox|email|emails|morning)|what(?:'s| is) (?:urgent|important|burning|on fire|waiting(?: for me)?) (?:in|for) (?:my|the) (?:inbox|mail|mailbox|email)|(?:anything|is there anything|is anything) (?:urgent|important|on fire) in (?:here|there|my (?:inbox|mail|mailbox)|the inbox)|"
                     r"(?:catch me up|brief me|give me (?:an? |the )?(?:rundown|overview|summary)) (?:on|of) my (?:inbox|mail|mails|mailbox|email|emails)|what (?:should|do) i (?:answer|deal with|handle|tackle|do) first(?: (?:in my (?:inbox|mail))?)?|(?:sort|order|rank) my (?:inbox|mail|mails) by (?:what's |what is )?(?:urgency|urgent|importance|most urgent|priority))(?: (?:today|this morning|now|right now|first|in order|the most urgent first|most urgent first|with me|please|before (?:lunch|noon)))*")
OTHERS = re.compile(r"(?:(?:so|ok|okay|and) )*(?:who(?: still)? (?:owes me|has(?:n't| not)(?: yet)? (?:answered|replied|written back|gotten back|got back)(?: (?:to )?me)?)(?: (?:an? )?(?:answer|reply|response))?|who (?:am i|i'm)(?: still)? waiting (?:for|on)|(?:who|what) am i still waiting (?:for|on)|(?:which|what) (?:of my )?(?:e ?mails?|mails?|questions)(?: of mine)? (?:has|have) (?:not been|nobody|no one|gone un)(?: ?)answered)(?: (?:yet|still|from (?:others|people)))*")


# ---- how he writes ----------------------------------------------------------------
Style = namedtuple("Style", "greet close long bang emoji of sure name")
_HI = r"hi|hey|hello|hiya|dear|good (?:morning|afternoon|evening)|morning|hallo|moin|liebe[r]?|sehr geehrte[r]?|guten (?:morgen|tag|abend)|hola|buenos días|querid[oa]|bonjour|salut|cher|chère|ciao|buongiorno|car[oa]|olá|oi|hoi|beste|cześć|hej"
GREETS = re.compile(rf"(?i)^\s*(?P<hi>{_HI})\b(?P<name>(?: (?:mr|mrs|ms|dr|frau|herrn?|both|all|team|there|everyone|again)\.?)?(?: [^\W\d_][\w'’.-]*){{0,2}}?)(?P<end>\s*[,!:\u2013-]|\s*\n)")
CLOSES = re.compile(r"(?i)^(?:(?:many |kind(?:est)? |best |warm(?:est)? |with (?:kind |best )?)?(?:regards|wishes)|best|thanks(?: a lot| again| so much)?|thank you|many thanks|cheers|all the best|talk soon|see you(?: soon| then)?|yours(?: sincerely| truly)?|sincerely|take care|love|xx?|ciao|lg|vg|mfg|viele grüße|liebe grüße|beste grüße|mit freundlichen grüßen|grüße|gruß|danke|saludos|un saludo|cordialement|bien à vous|bises|merci|cordiali saluti|saluti|grazie|abraços?|obrigad[oa]|groet(?:en)?|met vriendelijke groet)\s*[,.!]?$")
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]|(?<!\\w)[:;]-?[)DP(](?!\\w)")


def closing(text, name):
    """The last lines of a mail that are its end and nothing it says: "Best,\nRobin"."""
    lines = [x.strip() for x in re.split(r"\n-- ?\n", own_words(text))[0].strip().split("\n") if x.strip()]
    first, out = {w for w in words.clean(name)}, []
    while lines and len(out) < 2 and (CLOSES.match(lines[-1]) and len(lines) > 1 or not out and first and set(words.clean(lines[-1])) and set(words.clean(lines[-1])) <= first):
        out.insert(0, lines.pop())
    return "\n".join(out)


def style(mine, to="", name=""):
    """How he writes, counted: how he greets, how he ends, how long. mine: his own mails, the newest first. to: the address it goes to, whose greeting counts first."""
    texts = [(m, own_words(m.text).strip()) for m in mine if own_words(m.text).strip()][:60]
    if len(texts) < 2:
        return None
    mail, _, _ = str(to or "").casefold().partition("@")

    def greets(some):
        some = [x for x in some if len(x[1].split()) > 6] or some          # "Thanks, got it." has no greeting, and says nothing about how a mail of his begins
        got = Counter((f"{g['hi']} {{name}}" if g["name"].strip() and plain(g["name"]) not in ("both", "all", "team", "there", "everyone", "again") else (g["hi"] + g["name"]).strip()) + (g["end"].strip() or ",") for _, t in some if (g := GREETS.match(t)))
        best, n = got.most_common(1)[0] if got else ("", 0)
        return best if n * 2 >= len(some) else ""
    theirs = [x for x in texts if to and str(to).casefold() in x[0].to.casefold()]
    ends = Counter(closing(t, name) for _, t in texts)
    close, n = max(((c, k) for c, k in ends.items() if c), key=lambda x: x[1], default=("", 0))
    long = sorted(len(t.split()) for _, t in texts)[len(texts) // 2]
    return Style(greets(theirs) if theirs else greets(texts), close, long, sum("!" in t for _, t in texts) / len(texts), sum(bool(EMOJI.search(t)) for _, t in texts) / len(texts), len(texts), n / len(texts), name)


def described(s):
    """The one line about it that a model gets."""
    if not s:
        return ""
    return (f"\nHow he writes himself, counted on this PC from {s.of} of his own mails: " + (f'begins "{s.greet}"' if s.greet else "mostly begins without a greeting") + (f', ends "{" / ".join(s.close.split(chr(10)))}"' if s.close and s.sure >= .5 else ", mostly ends without his name") +
            f", about {s.long} words" + (", often an exclamation mark" if s.bang > .4 else ", hardly any exclamation marks" if s.bang < .1 else "") + (", sometimes an emoji" if s.emoji > .2 else ", no emoji") + ".")


LEARN = re.compile(r"(?:(?:ok|okay|please|can you|now) )*learn (?:how i write|my (?:tone|style|way of writing|writing style))(?: (?:my )?(?:e ?mails?|mails?))?(?: (?:from my (?:sent )?(?:e ?mails?|mails?)|please|now))*")


def counted(s):
    """What was counted, for him."""
    return (f"I counted {s.of} of your sent mails, here on this PC: " + (f'you begin with "{s.greet.format(name="...")}"' if s.greet else "you mostly begin without a greeting") + (f', end with "{", ".join(x.rstrip(",") for x in s.close.split(chr(10)))}"' if s.close else "") + f" and write about {s.long} words.")


SIGNING = re.compile(r"(?i)\b(?:sign\w*|signature|my name|without (?:a )?name|regards|closing|sign-?off)\b")


def finished(text, s, said="", signature=""):
    """His own end under it, as he always writes it, if the model left it off; and not his name twice where the mail program puts a signature with it."""
    text = str(text).rstrip()
    if s and (first := next(iter(words.clean(s.name)), "")) and (m := re.search(rf"(?i)(?<=[.!?,]) +({re.escape(first)}[\w ]{{0,20}})\s*$", text)):       # "I am away. Robin": a name of its own line
        text = text[:m.start()] + "\n\n" + m[1]
    if SIGNING.search(said or ""):
        return text
    had = closing(text, s.name if s else "") if s else ""
    if s and s.close and s.sure >= .5:
        return text if had else f"{text}\n\n{s.close}"
    if signature and had and s and set(words.clean(s.name)) & set(words.clean(signature)) and set(words.clean(had)) <= set(words.clean(s.name)):
        return text[:text.rstrip().rfind(had.split("\n")[0])].rstrip()
    return text


# ---- reminders of an answer -------------------------------------------------------
_GOT = r"(?:has(?:n't| not)|have(?:n't| not)|does(?:n't| not)|do(?:n't| not)|did(?:n't| not)|is(?:n't| not)) (?:yet )?(?:answer(?:ed)?|repl(?:y|ied)|respond(?:ed)?|(?:written|write|gotten|got|get|come) back(?: to me)?|been in touch|(?:said|say) anything|wr(?:itten|ite|ote))(?: (?:me|back|to me|to this|to it|yet))*"
_WHO = r"(?P<who>[\w'’. -]{2,40}?)"
IF_SILENT = [re.compile(rf"(?:and )?(?:if|in case|when) {_WHO} {_GOT}(?: (?:by|until|till|before|on|within|in) (?P<when>.+?))?(?: then)? (?:remind|tell|nudge|ping|poke|warn) me(?: (?:about it|again))?(?: (?:on|by|at) (?P<when2>.+))?"),
             re.compile(rf"(?:please )?(?:remind|tell|nudge|ping|poke|warn) me (?:(?:on |by |at )?(?P<when2>[\w: ]+?) )?(?:if|in case) {_WHO} {_GOT}(?: (?:by|until|till|before|on|within) (?P<when>.+?))?"),
             re.compile(rf"(?:and )?(?:if|in case) (?:i|we) (?:do(?:n't| not)|have(?:n't| not)) (?:hear|heard|get|got|gotten)(?: (?:anything|an answer|a reply|back))*(?: from {_WHO})?(?: (?:by|until|till|before|within) (?P<when>.+?))?(?: then)? (?:remind|tell|nudge|ping|poke|warn) me(?: (?:about it|again))?(?: (?:on|by|at) (?P<when2>.+))?")]
HER = set("she he they it that one".split())


def until_when(text, now):
    """When he is reminded: "by Thursday" is Thursday at four, so that there is still time that day to do something about it. A time he gives is that time."""
    import mailweb
    said = re.sub(r"^(?:by|until|till|before|on|within|in) ", "", " ".join(str(text or "").split()))
    if re.fullmatch(r"(?:the )?end of (?:the |this )?week", said):
        said = "friday"
    if m := re.fullmatch(rf"(an?|\d{{1,3}}|{'|'.join(_NUM)}) (day|week|hour)s?(?: from now)?", said):
        n = int(m[1]) if m[1].isdigit() else _NUM.index(m[1]) + 1 if m[1] in _NUM else 1
        t = now + dt.timedelta(**{m[2] + "s": n})
        return t if "hour" in said else t.replace(hour=16, minute=0, second=0, microsecond=0)
    if re.fullmatch(r"(?:the )?(?:end of (?:the )?day|tonight|today)", said):
        return max(now.replace(hour=17, minute=0, second=0, microsecond=0), now + dt.timedelta(hours=1))
    got = mailweb.timed(said, now)
    if not got:
        raise Trouble('say until when he waits, such as "Thursday" or "2027-01-05 10:30"')
    return got[0].replace(hour=16) if got[2] else got[0]


def if_silent(said):
    """{who, when} out of "if she hasn't answered by Thursday, remind me", or None."""
    m = next((m for rule in IF_SILENT if (m := rule.fullmatch(said))), None)
    if not m or not (when := m["when"] or m["when2"]):
        return None
    who = (m["who"] or "").strip()
    return dict({} if not who or who in HER else {"from": who}, when=when)


_NOT_YET = r"(?:has(?:n't| not)|have(?:n't| not)|did(?:n't| not)|does(?:n't| not)|do(?:n't| not))(?: yet| still)*"
HE_OWES = re.compile(rf"(?i)\bi(?: still)? {_NOT_YET} (?:answer(?:ed)?|repl(?:y|ied)|respond(?:ed)?|(?:written|write|gotten|got|get) back)\b|"                       # "if I haven't answered Tom"
                     rf"\b(?!i\b)[\w.'’-]+(?: still| yet)* {_NOT_YET} (?:heard|hear)(?: back)?\b(?! from (?!me\b))|"                                           # "if Anna hasn't heard back"
                     rf"\b(?!i\b)[\w.'’-]+(?: still| yet)* {_NOT_YET} (?:got|gotten|get|had|have|received|receive) (?:her|his|their|an|any|my|the) (?:answer|reply|response)\b(?! (?:to|from) (?!me\b))|"
                     r"\b(?:is|are)(?: still)? waiting (?:for|on) (?:me|my|an? (?:answer|reply|response) from me)\b")


def he_owes(said):
    """Is it his own answer that has to come, and not hers? "Remind me if Anna hasn't got her answer": he owes it."""
    return bool(HE_OWES.search(" ".join(str(said or "").replace("’", "'").split())))


bare_subject = lambda text: plain(re.sub(r"(?i)^(?:\s*(?:re|aw|sv|rif|res|odp|fwd?|wg|tr|rv)\s*(?:\[\d+\])?\s*:\s*)+", "", str(text or "")))


def heard_from(mails, wait, since):
    """Has this one answered since then? "yes", "other" for a mail about something else, or "no"."""
    who = str(wait.get("mail") or "").casefold()
    if wait.get("mine"):                    # his own answer to that one
        return "yes" if any(m.mine and who in m.to.casefold() and m.at.timestamp() > since and (not wait.get("subject") or bare_subject(m.subject) == bare_subject(wait["subject"])) for m in mails) else "no"
    new = [m for m in mails if m.mail.casefold() == who and m.at.timestamp() > since]
    return "yes" if any(not wait.get("subject") or bare_subject(m.subject) == bare_subject(wait["subject"]) for m in new) else "other" if new else "no"


# ---- an invitation ----------------------------------------------------------------
Invitation = namedtuple("Invitation", "title start end whole name mail place")


def invitation(whole):
    """What the invitation inside a mail says, or None. whole: the mail as it came."""
    for part in whole.walk() if whole is not None else ():
        if part.get_content_type() != "text/calendar":
            continue
        text = part.get_content()
        text = re.sub(r"\r?\n[ \t]", "", text if isinstance(text, str) else text.decode("utf-8", "replace"))
        if not re.search(r"(?im)^METHOD:REQUEST", text):
            return None
        text = (re.search(r"(?s)BEGIN:VEVENT.*?END:VEVENT", text) or [text])[0]
        line = lambda name: (m := re.search(rf"(?im)^{name}((?:;[^:\n]*)?):(.*)$", text)) and (m[1], re.sub(r"\\([,;\\])", r"\1", m[2].strip()).replace("\\n", " "))

        def at(name):
            if not (got := line(name)):
                return None
            try:
                t = dt.datetime.strptime(got[1][:15], "%Y%m%dT%H%M%S") if "T" in got[1] else dt.datetime.strptime(got[1][:8], "%Y%m%d")
            except ValueError:
                return None
            if got[1].endswith("Z"):
                return t.replace(tzinfo=dt.timezone.utc).astimezone().replace(tzinfo=None)
            if z := re.search(r'TZID="?([^";:]+)', got[0]):
                import zoneinfo
                try:
                    return t.replace(tzinfo=zoneinfo.ZoneInfo(z[1])).astimezone().replace(tzinfo=None)
                except (zoneinfo.ZoneInfoNotFoundError, ValueError):       # a zone of its own making: then as it is written
                    pass
            return t
        start, boss = at("DTSTART"), line("ORGANIZER")
        mail = boss and re.sub(r"(?i)^mailto:", "", boss[1])
        name = boss and (m := re.search(r'(?i)CN="?([^";:]+)', boss[0])) and m[1]
        if not start:
            return None
        return Invitation((line("SUMMARY") or ("", ""))[1], start, at("DTEND") or start + dt.timedelta(hours=1), "T" not in line("DTSTART")[1], name or mail or "", mail or "", (line("LOCATION") or ("", ""))[1])
    return None


ANSWER = dict(yes="accept", accept="accept", accepted="accept", join="accept", no="decline", decline="decline", declined="decline", maybe="maybe", tentative="maybe", propose="propose", other="propose")
INVITED = [("accept", re.compile(r"(?:(?:ok|okay|yes|yeah|please|just) )*(?:accept (?:it|this|that|(?:the|this|that|her|his|their) (?:invitation|invite|meeting|appointment|call|event))|say yes to (?:the|this|that|her|his|their) (?:invitation|invite|meeting))(?: (?:please|now))*")),
           ("decline", re.compile(r"(?:(?:ok|okay|no|please|just) )*(?:decline (?:it|this|that|(?:the|this|that|her|his|their) (?:invitation|invite|meeting|appointment|call|event))|(?:say no to|turn down) (?:the|this|that|her|his|their) (?:invitation|invite|meeting))(?: (?:please|now))*")),
           ("maybe", re.compile(r"(?:(?:ok|okay|please|just) )*(?:(?:accept (?:it|this|that) tentatively|tentatively accept(?: (?:it|this|that|the (?:invitation|invite|meeting)))?|say maybe to (?:it|this|that|the (?:invitation|invite|meeting))|answer maybe))(?: (?:please|now))*"))]
