"""Short requests by example. Compare meanings, never edit distance to an order.

A part gives examples, equivalent expressions and the modifiers that don't
change its answer. Order can vary; *every* other word must still be accounted
for. Two possible meanings, a different number or a new qualifier: pass.
No user text is stored, learned, or used to build an executable step here.
"""
import functools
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
