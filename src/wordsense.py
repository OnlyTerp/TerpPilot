"""Short requests by example. Compare meanings, never edit distance to an order.

A part gives examples, equivalent expressions and the modifiers that don't
change its answer. Order can vary; *every* other word must still be accounted
for. Two possible meanings, a different number or a new qualifier: pass.
No user text is stored, learned, or used to build an executable step here.
"""
import functools
import json
import re

import words


PREFIX = re.compile(r"^(?:(?:hey(?: terp(?: ?pilot)?| assistant)?|terp(?: ?pilot)?|ok(?:ay)?|yo|please|kindly|now|just|quickly|real quick|uh|um|go ahead and|go on and|"
                    r"(?:could|can|would|will) you(?: mind)?|do you mind|quick favou?r|do me a favou?r and|i(?:'d| would) like you to|i (?:need|want) you to) )+")
SUFFIX = re.compile(r"(?: (?:please|for me|thanks(?: a lot)?|thank you|now|right now|right away|real quick|quickly|if you would|(?:could|can|will|would) you))+$")
# A reason is not a second instruction. Only a short first-person observation
# in the same clause, never another imperative, quoted text or conjunction.
REASON = re.compile(r" so (?:that )?i can (?:see|check|inspect|view|read|look at|watch|review)"
                    r"(?: (?:my|the|this|that|it|scene|setup|settings|screen|window|preview|stream|document|file|example|code)){0,4}[.?!]*$")
LITERAL = re.compile(r"[^\w ',.!?:;…–—\-]|(?<!\w)'|'(?!\w)|\b(?:can|could|will|would|should|do(?! i have\b)|did|may|must) i\b|"
                     r"\b(?:how (?:do|can|to)|if(?! you would[.!?]*$)|unless|then|whether)\b")


HESITATES = frozenset(("uh", "um", "uhm", "er", "erm", "hmm"))


@functools.lru_cache(1)          # each part that compares by meaning asks for the same words of the same order. Only that one, until the next comes
def phrase(goal):
    if not goal or len(goal) > 280:
        return ''
    text = words.names(goal).casefold().replace('’', "'")
    if LITERAL.search(text):
        return ''
    return SUFFIX.sub('', PREFIX.sub('', ' '.join(w for w in re.findall(r"[\w']+", REASON.sub('', text)) if w not in HESITATES)))


class Meaning:
    def __init__(self, key, *examples, ignore='', omit='', reject='', **equivalents):
        self.key = key
        self.ignore = frozenset(ignore.split())
        self.reject = re.compile(reject) if reject else None
        # Match whole phrases first, e.g. 'the file in front of me'. Capture
        # labels are separate from literal words, so the user cannot name one.
        if omit:
            equivalents = {'skip': omit, **equivalents}
        self.groups = re.compile(r"(?<![\w'])(?:" + '|'.join(f'(?P<{name}>{pattern})' for name, pattern in equivalents.items())
                                 + r")(?![\w'])") if equivalents else None
        self.examples = frozenset(self.signature(phrase(s)) for s in examples)
        if not self.examples or not all(self.examples):
            raise ValueError(f'No distinguishing words in example for {key}')
        # What stands in every example has to be in his words as well. One look for the rarest of it spares most orders the rest.
        always = [name for name in equivalents if all('$' + name in s for s in self.examples)]
        self.need = re.compile(rf"(?<![\w'])(?:{min((equivalents[n] for n in always), key=len)})(?![\w'])") if always else None

    def signature(self, text):
        if not text or self.reject and self.reject.search(text):
            return None
        terms = set()
        if self.groups:
            def take(m):
                if m.lastgroup != 'skip':
                    terms.add('$' + m.lastgroup)
                return ' '
            text = self.groups.sub(take, text)
        terms.update(t for t in text.split() if t not in self.ignore)
        return frozenset(terms)


def match(text, parts, *, initial=None):
    """Compare even across parts. A literal slot parser may already have a candidate."""
    if not text:
        return initial
    found = initial
    for part in parts:
        if part.need and not part.need.search(text):
            continue
        if part.signature(text) in part.examples:
            if found is not None and found != part.key:
                return None
            found = part.key
    return found


# ---- the same part for the brain ------------------------------------------------
COMMON = frozenset("the and for you your with that this these those what whats how can could would will please just now are was were has have had does did "
                   "about into from out them they there here his her its one some any all not but then than let lets get got give want need make tell show "
                   "off own over put too when where which who why hey terp okay thanks yes".split())


def terms(text):
    """The words that say what it is about, without their endings: "receipts" and "receipt", "stopped" and "stop"."""
    out = set()
    for w in re.findall(r"[a-z]{3,}", text.casefold()):
        if w not in COMMON:
            w = re.sub(r"(?<=[a-z]{3})(?:ings?|e?d|e?s)$", "", w)
            out.add(re.sub(r"([bdglmnprt])\1$", r"\1", w).removesuffix("e") if len(w) > 3 else w)
    return out


# "Close the browser tab" and "read me the first lines" are said of every window. In front of one that a part knows they do not mean the part
ANYWHERE = terms("window screen tab browser page app program open close click press button type write message file folder box line text copy paste search find look read reading say send sending save take new switch next last document run running")
POINTS = re.compile(r"(?i)\b(?:this|that|that's|thats|these|those|it|it's|its|here|here's|both|them)\b")
# "Click the button that says Save", "read me the first lines of this document": what to do is named, and it is no question about what is in front
HANDS = re.compile(r"(?i)\b(?:click|press|tap|type|send|text|copy|paste|scroll|minimi[sz]e|maximi[sz]e|close|switch|play|pause|skip|mute|remind|screenshot|read me|find the word)\b")


class Brief:
    """What a part tells the brain, kept beside its examples for the matcher. One for each part, as BRIEF of its class.

    does   what it does, in one sentence
    steps  (step, words that it answers): one whole step for each thing it can do, with every field that needs. A model copies an
           example, and guesses at a list of names
    fields what may stand in them, and what may not
    isnt   what it is not for, and what is
    front  does it work in this window: False, True, or "now" if it is so near that his words need not name it. Without it the part is there everywhere
    words  more words that people say for it. They only help to choose it, and the brain never sees them
    holds  (step, his words) -> why this step is not what he asked for, or "". For an add-on, which cannot see his words. A part of our own looks itself
    least  so many words of his have to be among them, unless it is "now", see near. One alone is in every other request

    Only the likeliest few go along with a question, see Host.likely. It is a constant of the program: nothing from a window, a file, an
    agent or a page is ever put into it. The part checks each field against what he said, however the step came about."""
    ROOM = 1700         # characters, about 450 tokens

    def __init__(self, does, *steps, isnt, fields="", front=None, words="", least=2, holds=None):
        if not (does and isnt and steps and all(step.get("do") and said for step, said in steps)):
            raise ValueError("a description needs what the part does, a step with its words, and what it is not")
        self.steps, self.front, self.least, self.holds = steps, front, least, holds
        self.text = "\n".join([does, *(f"{json.dumps(step, ensure_ascii=False, separators=(',', ':'))}  {said}" for step, said in steps), *filter(None, [fields]), f"Not for {isnt}"])
        if len(self.text) > self.ROOM:
            raise ValueError(f"{len(self.text)} characters are too many for one description: at most {self.ROOM}")
        self.terms = terms(" ".join([does, words, *(said for _, said in steps)]))

    def score(self, goal):
        """How many of his words are among those that this part is asked for with."""
        return len((terms(goal) & self.terms) - (ANYWHERE if self.front else frozenset()))

    def near(self, goal):
        """May he mean what is in front, for a part that knows this window? By one of its words, or by pointing at it: "is this okay". Not with "how many ounces are in a cup"."""
        return bool(self.score(goal) or POINTS.search(goal) and not HANDS.search(goal))
