"""Short team requests. A spoken follow-up isn't a planner step or a blanket approval."""
import re
import time

from agent_connect.core import DONE, WORKING

EVERYONE = r"(?:everyone|everybody|the crew|the team|all (?:of )?them|(?:all )?(?:my |the )?(?:coding |ai )?agents)"
WHO = r"(?:who|which (?:ones?|agents?)|what agents?)"
STATUS = re.compile(rf"(?:what(?:s| is| are) {EVERYONE} (?:doing|up to|working on)|how(?:s| is| are) {EVERYONE} doing|"
                    rf"(?:give me|show me) (?:a |the )?(?:rundown|status|update|overview) (?:of|on) {EVERYONE})(?: right now| now)?")
WAITING = re.compile(rf"(?:anybody|anyone|any agents?) (?:still )?(?:waiting|blocked|stuck)(?: on me| for me)?|"
                     rf"{WHO} needs? (?:my (?:input|help|answer)|me)")
PERMISSION = re.compile(rf"{WHO}(?:s| is| are)? (?:still )?(?:asking|waiting) for (?:my |a )?(?:approval|permission|yes|ok)")
PROGRESS = re.compile(rf"{WHO}(?:s| is| are| has| have)? (?:still |just )?(?P<state>working|running|busy|done|finished)"
                      r"(?: (?:while i was (?:away|gone|out)|in the (?:last|past) hour))?(?P<changes> and what changed)?")
NAMED = r"(?:the |my )?[\w+#.-]+(?: [\w+#.-]+){0,6}? (?:agent|session)"
ONE = rf"(?:it|that (?:one|agent)|{NAMED})"
ABOUT = [(re.compile(pattern), kind) for pattern, kind in (
    (rf"what(?:s| is) (?P<name>{NAMED}) (?:doing|working on|up to)", "doing"),
    (rf"what (?:did|does) (?P<name>{ONE}) (?:just )?(?:ask|want|need)(?: me)?", "question"),
    (rf"what(?:s| is) (?P<name>{ONE}) (?:asking|waiting for)", "question"),
    (r"(?:read|repeat|say)(?: me)? (?:that|the|its) (?:last )?question(?: again)?", "question"),
    (rf"what did (?P<name>{ONE}) (?:just )?(?:say|reply|answer)", "reply"),
    (rf"what did (?P<name>{ONE}) (?:just )?(?:change|touch)", "changed"),
    (rf"(?:open|bring up|switch to|show me) (?P<name>{ONE})", "open"),
    (rf"(?:(?:its|it is) stuck )?(?:give (?P<name>{ONE}) a (?:nudge|push)|nudge (?P<other>{ONE}))", "nudge"),
)]
# Bind at the first complete address before "to" or "that"; an internal
# "agent" or an initial "IT" may itself be part of the title.
TELL = re.compile(rf"(?:tell|ask) (?!me\b)(?P<name>(?:{ONE})(?= (?:to|that) )|{ONE}) (?:to |that )?(?P<body>.+)", re.I)
# "Tell it like it is" and "ask it nicely" hand nothing over
HANDS = re.compile(r"(?:tell|ask) (?:it|that (?:one|agent)) (?:(?:to|that|if|whether|what|which|when|where|why|how) \S|(?:yes|yeah|yep|ok|okay|sure|no|go ahead)\b)", re.I)
STOP = re.compile(rf"(?:tell|ask) {EVERYONE} to (stop|pause) after (?:this|the current)(?: (?:step|task|turn|run))?")
BLANKET = re.compile(rf"(?:tell|ask) {EVERYONE} (?:to )?(?:yes|ok|okay|go ahead|proceed|approve.*|allow.*)")
START = re.compile(r"(?:start|spin up|launch) (?:one|(?:a |an )?(?:new |fresh )?agent) (?:on|to) (.+) in this (repo(?:sitory)?|project|workspace)", re.I)
CHOICE = re.compile(r"(?:(?:no|i meant|use) )?(?:the )?([\w+#-]+(?: [\w+#-]+){0,6}) (?:one|agent|session)")
TESTS = re.compile(r"(?:yes|yeah|okay|ok) (?:but )?(?:only|just) (?:run )?(?:the )?tests")
APPROVAL = re.compile(r"(?:yes|yeah|yep|sure|ok|okay|please do|go ahead|proceed|do it)\b|.*\b(?:permission|approve|allow|confirm|grant|authorize)\b")
# A connector must independently identify an ordinary question. These words
# can only take that option away, never turn a permission into a question.
PERMISSION_WORDS = re.compile(r"(?i)\b(?:yes|yep|yeah|ok(?:ay)?|sure|go ahead|go for it|do it|proceed|continue|"
                              r"allow\w*|approv\w*|accept\w*|authori[sz]\w*|confirm\w*|permission\w*|"
                              r"execute|run|push|publish|deploy|delete|remove|merge|commit|install|send|"
                              r"grant|pay|buy|order|pass ?(?:word|code)s?|secrets?|api keys?|tokens?|credential\w*|"
                              r"sudo|shell|command|git|apply|upload|erase|withdraw|transfer|overwrite|post|"
                              r"click|press|start|stop|cancel|launch|do that)\b")
QUESTION = re.compile(r"(?i)^(?:what|which|when|where|who|how)\b[^?]*\?$")


def restricted(text):
    import words
    plain = re.sub(r"[\W_]+", " ", words.plain(text).casefold()).strip()
    return APPROVAL.match(plain) or PERMISSION_WORDS.search(plain)


def job_name(number, job):
    return f"Agent {number} {job['task']}"


class Request(dict):
    """The body stays out of the public step. A copied dict can't send a message."""
    def __init__(self, owner, kind, raw, name='', body='', choice=None):
        super().__init__(do='agent', act='team', aloud=True)
        self.owner, self.turn, self.kind, self.raw = owner, owner.turn, kind, raw
        self.name, self.body, self.choice = name, body, choice
        self.prior = owner.lately(opening=kind == "open") if name.lower() in ("it", "that one", "that agent") else None
        self.used = False


def title(name):
    """A chat's own words in "the login agent"."""
    return re.sub(r"(?i) (?:agent|session)$", "", name)


def match(owner, text, raw):
    if not text or len(text) > 400 or len(raw) > 600 or '\n' in raw or '\r' in raw:
        return
    clean = text.replace("'", '')
    if STATUS.fullmatch(clean) and clean != "how are the agents doing":
        return dict(do='agent', act='status', aloud=True)
    if WAITING.fullmatch(clean):
        return dict(do='agent', act='waiting', aloud=True)
    if PERMISSION.fullmatch(clean):
        return Request(owner, 'permission', raw)
    if m := PROGRESS.fullmatch(clean):
        if m['changes']:
            return Request(owner, 'changes', raw)
        state = DONE if m['state'] in ('done', 'finished') else WORKING
        return dict(do='agent', act='which', state=state, aloud=True)
    if STOP.fullmatch(clean):
        return Request(owner, 'stop', raw, body=clean.split(' to ', 1)[1])
    if BLANKET.fullmatch(clean):
        return Request(owner, 'decline', raw)
    literal = raw.strip().rstrip('.! ')
    if m := START.fullmatch(literal):
        return Request(owner, 'start', raw, body=m[1])
    if m := TELL.fullmatch(literal):
        if m['name'].lower() in ("it", "that one", "that agent") and not HANDS.match(literal):
            return
        return Request(owner, 'tell', raw, m['name'], m['body'])
    # Plain speech drops the signs distinguishing C, C# and C++.
    named = re.sub(r"[,!?]", " ", literal.lower().replace("'", "").replace("’", ""))
    named = " ".join(named.split())
    for pattern, kind in ABOUT:
        if m := pattern.fullmatch(named):
            name = m.groupdict().get('name') or m.groupdict().get('other') or 'it'
            request = Request(owner, kind, raw, name)
            if request.prior or name.endswith((' agent', ' session')):
                return request
            return
    choice = owner.team_choice
    if choice and time.monotonic() < choice[0]:
        # Politeness around a title isn't part of it. Keep the literal address
        # for deliveries and for names whose punctuation distinguishes them.
        if choice[2] == 'open' and not re.search(r"[+#.-]", named):
            named = clean
        if m := CHOICE.fullmatch(named):
            return Request(owner, 'choice', raw, m[1], choice=choice)
