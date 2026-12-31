"""When a question should be looked up in the background although nobody said "research", "look into" or "find out".

"Why is error 0x80070005 happening", "compare the top three standing desks under 500" and "who won the game last night" need sources, and a brain that answers them from memory makes something
up. ResearchFallbackDetector.decide() says whether to start a read-only look on the web, and why. It starts nothing itself.

    decide(text)                                on the words alone: an error code, a comparison, news, several sources, a thing with a model number
    decide(text, planner="unknown_entity")      or "low_confidence": the planner gave up on it, so any question about the world will do

Whatever is not surely a question about the world stays with the planner: orders, questions about his own things or his screen, sums, the clock, the weather, dictation, and everything
with a secret or an address of a person in it, because a query leaves this PC. The words are English; in other languages only an error code and the planner's own answer count.
"""
import re
from dataclasses import dataclass

import privacy
import sums

MISSES = ("unknown_entity", "low_confidence")          # what a planner can say about a question it cannot answer
EXPLICIT = re.compile(r"(?i)\b(?:re-?search(?:es|ed|ing)?|look(?:s|ed|ing)? into|f(?:ind|ound)(?:ing)? out)\b")
MOST = 60                       # words. Longer than that is a text, not a question
# How sure each reason is, to put them in order. Set by hand: not measured, and no probability
SURE = dict(error_code=.95, comparison=.9, multi_source=.85, current_fact=.8, unknown_entity=.7, low_confidence=.65)

LEAD = re.compile(r"(?i)^(?:(?:hey|hi|ok|okay|so|well|um+|uh+|and|then|also|now|please|just|quickly|actually|terp ?pilot|terp|"
                  r"(?:can|could|would|will) you|i (?:want|need|would like|'d like) (?:you )?to(?: know)?|i'd like (?:you )?to(?: know)?|i wonder|i'm wondering|do you know|any idea|"
                  r"(?:tell|show|give) me(?: about)?|explain(?: to me)?|let me know)(?:[\s,.!:]+|$))+")
# What begins like this is something to do on this PC or for somebody, and never a question
ACTS = re.compile(r"(?i)^(?:open|close|quit|exit|launch|start|stop|pause|resume|play|skip|run|restart|reboot|shut|lock|unlock|log|sign|sleep|hibernate|set|turn|switch|mute|unmute|click|press|tap|hit|"
                  r"select|highlight|scroll|zoom|drag|drop|move|copy|paste|cut|undo|redo|delete|remove|erase|wipe|empty|clear|trash|uninstall|install|update|download|upload|save|rename|print|send|reply|"
                  r"forward|email|e-mail|mail|message|text|call|dial|post|publish|share|submit|buy|order|pay|book|cancel|type|write|dictate|enter|insert|fill|put|add|create|make|build|edit|change|fix|"
                  r"replace|format|sort|remind|schedule|snooze|minimi[sz]e|maximi[sz]e|resize|focus|go|take|record|capture|screenshot|connect|disconnect|enable|disable|volume|brightness|louder|quieter|"
                  r"read|check|summari[sz]e|translate|remember|forget|kill|end|hang|hold|wait|don't|do not|never)\b")
JOINS = re.compile(r"(?i)[,;.!?]\s+|\s+(?:and|then|also|but|or)\s+")
ASKS = re.compile(r"(?i)^(?:(?:what|who|where|when|why|how|which|whose)(?:'s|'re|'d|s)?|is|are|was|were|does|do|did|has|have|can|could|will|would|should)\b")
SEEKS = re.compile(r"(?i)^(?:find(?: me)?|recommend|suggest|the best|best|top)\b")

ERROR = re.compile(r"\b0[xX][0-9a-fA-F]{8}\b|(?i:(?:\berror)(?: codes?| numbers?)?(?: is|:)? ?#?-?(?:0x[0-9a-f]{2,8}|[a-z]{0,6}-?\d{2,10})\b|\bstop ?code\b|\bblue ?screen\b.*\b[a-z]+_[a-z_]+\b|\bkb\d{6,7}\b)|"
                   r"\b(?:ERR|ERROR|STATUS|DXGI|HRESULT|WHEA|DPC|IRQL|KERNEL|CRITICAL|PAGE|SYSTEM|VIDEO|DRIVER|MEMORY)_[A-Z0-9_]{3,}\b|\bE(?:NOENT|ACCES|PERM|CONNREFUSED|CONNRESET|ADDRINUSE|TIMEDOUT|RESOLVE)\b")
COMPARES = re.compile(r"(?i)^compare\b|^(?:the )?differences? between .+ and\b|\w (?:vs\.?|versus) \w")
RATHER = re.compile(r"(?i)\bcompared? (?:to|with)\b|\bcompare\b|\bdifferences? between .+ and\b|\balternatives? to\b|\bpros and cons\b|\b(?:better|faster|cheaper|safer|quieter|stronger|healthier)\b.*\b(?:or|than)\b|\bwhich\b.*\b(?:better|best|cheapest|fastest|safest)\b|"
                    r"\b(?:best|cheapest|fastest|safest|top(?: \d+| two| three| four| five| ten)?) (?:[\w-]+ ){1,5}(?:under|below|for|in|between|to buy)\b")
SOURCES = re.compile(r"(?i)\b(?:reviews?|reviewers|experts?|critics|people|studies|scientists|doctors|economists|users) (?:say|saying|think|thinking|recommend|agree|show)\b|\bare there (?:[\w-]+ ){0,4}studies\b|"
                     r"\b(?:multiple|several|different|independent|reliable) sources\b|\baccording to (?:experts|studies|reviews|several|multiple)\b")
NEWS = re.compile(r"(?i)\b(?:last night|yesterday|today|tonight|this (?:week|weekend|month|season|year|morning)|last (?:week|weekend|month|season|year)|right now|currently|current|latest|newest|recent(?:ly)?|"
                  r"20[2-9]\d|who won|who(?:'s| is) winning|score of|release date|com(?:e|es|ing) out|(?:stock|share) price|price of|exchange rate|how much (?:does|do|is|are) .+ (?:cost|worth)|how much .+ costs?)\b")
THING = re.compile(r"\b(?:what|who)(?:'s| is| are|s)? (?:an? |the )?.*?(?:\b[A-Za-z]+-?\d{3,}[A-Za-z]*\b|\b[A-Z][A-Za-z]+ \d{3,}[A-Za-z]*\b)", re.I)

# His own things, what stands on his screen, and TerpPilot itself. The web knows nothing about them
HIS = re.compile(r"(?i)\b(?:my|mine|our|ours|his|her|their)\b")
SELF = re.compile(r"(?i)(?<!should )(?<!can )(?<!could )(?<!how do )(?<!how would )\b(?:i|i'm|i've|i'd)\b|\b(?:me|we|us|you|your|yours|yourself)\b")
NOUNS = (r"(?:files?|folders?|documents?|spreadsheets?|sheets?|pdfs?|invoices?|receipts|tabs?|windows?(?! (?:update|\d|version|defender|server))|drafts?|screenshots?|photos?|pictures?|recordings?|e-?mails?|messages?|chats?|"
         r"inbox|calendar|meetings?|appointments?|notes?|reminders?|timers?|alarms?|clipboard|screen|desktop|volume|brightness|battery|microphone|mic|webcam|notifications?|buttons?|page|paragraphs?|selection|cursor|"
         r"downloads?|contacts?|wi-?fi|bluetooth|disk space|recycle bin|trash|branch(?:es)?|commits?)")
NEAR = re.compile(rf"(?i)\b{NOUNS}\b|\b(?:say|said|told|wrote|sent)\b|^who(?:'s| is| was) [\w'-]+\W*$|"          # what somebody he knows said, and "who is Bob"
                  r"\b(?:open|running|playing|selected|installed|muted|paused|on|off)(?: right now| now| currently)?\W*$")          # "is Chrome open right now"
THESE = re.compile(rf"(?i)\b(?:the|these|those|both|which|two|this|that) (?:\w+ ){{0,2}}{NOUNS}\b|\b(?:these|those)\b|\b(?:this|that) (?:one|text|site|website|app|program|video|song|price|product|article)\b|"
                   r"\b(?:it|this|that|them|here)[?.!\s]*$|\b[\w-]+\.(?:docx?|xlsx?|pptx?|pdf|txt|csv|md|py|js|json|png|jpe?g|zip|exe)\b|[A-Za-z]:\\")
VAGUE = re.compile(r"(?i)\b(?:is|was|does|did|has|will|can|why's|what's) (?:it|this|that|he|she|they)\b(?! (?:true|safe|worth|possible|legal|better|healthy|bad)\b)")
OWN = re.compile(r"(?i)\bwhat (?:time|day|date) is (?:it|today)\b|\b(?:what(?:'s|s| is) )(?:the |today's )?(?:current |exact )?(?:time|date|day)(?: (?:today|now|right now|in .+))?\W*$|"
                 r"\b(?:weather|forecast|temperature|raining|snowing|going to (?:rain|snow)|playing right now)\b")          # TerpPilot answers these itself
PERSON = re.compile(r"[\w.+-]+@[\w-]+\.\w+|(?<!\w)\+\d[\d ()-]{8,}\d|\b\(?\d{3}\)?[ -]\d{3}[ -]\d{4}\b")


@dataclass(frozen=True)
class Decision:
    """What came of it. trigger_kind is only set when research should start; reason says in a word why, or why not."""
    triggered: bool
    reason: str
    trigger_kind: str = ""
    confidence: float = 0.0
    query_sanitized: str = ""
    had_explicit_keyword: bool = False
    read_only: bool = True          # whoever starts it may only read

    def __bool__(self):
        return self.triggered


def bare(text):
    """Without "hey Terp, can you tell me" in front."""
    return LEAD.sub("", " ".join(text.replace("\u2019", "'").split()))


def acts(said):
    """Is any part of it something to do? A single word behind an "and" is not: "the difference between copy and move"."""
    first, *more = JOINS.split(said)
    return bool(ACTS.match(first) or any(ACTS.match(x := bare(part)) and " " in x.strip(" .?!") for part in more))


def kind(said, planner=""):
    """(what kind of question it is, or "", and why not)."""
    if ERROR.search(said):                      # also "why does my PC say error ...": the code is what is looked up
        return "error_code", ""
    if HIS.search(said) or THESE.search(said) or VAGUE.search(said):
        return "", "local"
    asks = bool(ASKS.match(said))
    if COMPARES.search(said) or (asks or SEEKS.match(said)) and RATHER.search(said):
        return ("", "built_in") if sums.answer(said) or not re.search(r"[^\W\d_]", re.sub(r"(?i)\b(?:what|is|what's|the|differences?|compare|between|and|vs|versus)\b", "", said)) else ("comparison", "")
    if not asks:
        return "", "not_a_question"
    if SELF.search(said) or not (sources := SOURCES.search(said)) and NEAR.search(said):          # "what do reviewers say", and not "what did Bob say"
        return "", "local"
    if OWN.search(said) or sums.answer(said):
        return "", "built_in"
    if sources:
        return "multi_source", ""
    if NEWS.search(said):
        return "current_fact", ""
    if planner in MISSES:
        return planner, ""
    return ("unknown_entity", "") if THING.search(said) else ("", "no_signal")


class ResearchFallbackDetector:
    """log: called as log("research_fallback", trigger_kind=..., ...) for every start, like Session.log. Nothing else is written, and never the words as they were said."""

    def __init__(self, log=None):
        self.log = log

    def decide(self, text, planner="", dictating=False):
        text = str(text or "").strip()
        explicit = bool(EXPLICIT.search(text))
        no = lambda why: Decision(False, why, query_sanitized=privacy.clean(text), had_explicit_keyword=explicit)
        if dictating:
            return no("dictation")
        if not text or len(text.split()) > MOST:
            return no("no_question")
        if privacy.secret(text) or PERSON.search(text):         # before anything else is made of it: a query goes to somebody else's server
            return no("private")
        if explicit:                            # he asked for it himself: that way is there already, and two would start
            return no("explicit")
        said = bare(text)
        if acts(said):
            return no("action")
        what, why = kind(said, planner)
        if not what:
            return no(why)
        row = dict(trigger_kind=what, confidence=SURE[what], query_sanitized=privacy.clean(text), had_explicit_keyword=False)
        if self.log:
            self.log("research_fallback", **row)
        return Decision(True, what, **row)
