"""Does he only ask? "Can you make it bold?", "why don't you add a row" and "could you fix that?" only sound like questions, and whatever may be an order counts as one. English only."""
import re

import tongue
import words

# These ask for something to be done, wherever they stand in the sentence
ORDERS = re.compile(r"\b(?:can|could|would|will|won't|can't|couldn't|wouldn't|shall|may|might)\b|\bwhy (?:not|don't|doesn't|aren't|isn't|won't|haven't)\b|\b(?:how|what) about\b|\bwhat if\b|\bwhat (?:do|would) you say\b|"
                    r"\bany chance\b|\bway to\b|\b(?:is|was) (?:it|there) (?:possible|ok|okay|alright|all right|fine|(?:a|any) (?:way|chance))\b|\b(?:should|shouldn't) (?:we|you|it|this|that|the|these|those)\b|\bmind (?:if|\w+ing)\b|"
                    r"\b(?:are|were) you (?:able|going|gonna|willing|ready)\b|\b(?:do|did|have) you (?:want|mean|mind|care)\b|\bdo you think\b|\bplease\b|\b(?:i|we) (?:want|need|wanted|needed|would like|have to|'d like)\b|\b(?:i'd|we'd) like\b|\blet's\b|\bhow (?:hard|difficult) (?:is|was|would)\b")
WH = r"(?:what|which|who|whom|whose|when|where|why|how)"
AUX = r"(?:is|are|am|was|were|do|does|did|has|have|had|should|isn't|aren't|wasn't|weren't|doesn't|didn't|hasn't)"
WHOM = r"(?:i|we|you|he|she|they|it|there|this|that|these|those|the|a|an|any|my|our|your|his|her|their|its|all|every\w*|some\w*|any\w*|no\w*|\w+)"
BEGINS = re.compile(rf"(?:{WH}(?:'s|'re|'d)\b|{WH}(?: [\w'$%-]+){{0,6}}? {AUX}\b|{WH} (?:time|day|date|year|version|colou?r|size|one|ones|page|file|line)\b|(?:how (?:much|many|long|far|big|old|often|late|soon|high|fast|tall|wide))\b|who \w+|(?:what|which(?: \w+)?) \w+(?:s|ed)\b|"
                    rf"(?:is|are|am|was|were|does|did|has|isn't|aren't|wasn't|weren't|doesn't|didn't|hasn't|haven't) {WHOM}\b|do (?:i|we|you|they|these|those|any\w*|people|my|our)\b|have (?:i|we|you|they|my|the)\b|should i\b|which of (?:my|the|these|those|our|his|her|their) \w+ \w+|any (?:new|more|unread|other)\b)")
LEADS = re.compile(r"(?:(?:hey|hi there|hi|hello|(?:good )?(?:morning|afternoon|evening)|quick one|terp ?pilot|terp|ok|okay|and|so|but|um|uh|er|oh|well|now|then|also|quick question|question|wait|sorry|just|tell me|remind me|thanks|thank you|great|cool|nice|good|perfect|hmm|yeah|yes|no|right|alright|by the way|btw)\b[\s,]*)+")
# "Can you tell me what files are in there" wants to be told. "Remind me when" and "tell me when it is done" want something later
TELLS = re.compile(rf"(?:(?:can|could|would|will) you )?(?:please |just |quickly )*(?:tell me|remind me|show me|let me know|explain(?: to me)?|check|see|look up|find out|say)(?: please)? (?=(?:{WH.replace('|when', '')}|if|whether)\b)")
PARTS = re.compile(r"[,;:\u2013\u2014]+\s*|\b(?:and then|and also|and|then|also|but|or)\b")

# What a question goes on with behind a comma or an "and". Anything else there may be the verb of an order
GOES_ON = re.compile(rf"(?:{WH}|{AUX}|do|does|{WHOM.replace('|' + chr(92) + 'w+)', ')')}|me|us|him|them|in|on|at|of|for|from|with|without|by|to|about|before|after|since|until|between|under|over|near|if|whether|because|than|as|not|only|even|still|really|exactly|\w+ly|today|tomorrow|yesterday|now|\d\S*|"
                     rf"[\w'-]+$)(?:\W|$)")
# "Is it done, if not save it": what comes behind these is an order, unless it asks as well: "and if not why", "if so in which folder"
IF_SO = re.compile(r"(?:[,;:\u2013\u2014]\s*|\b(?:and|then|also|but|or) )(?:if so|if not|if it is|in that case)\b[\s,;:\u2013\u2014]*(?:then\b[\s,]*)?(?=\w)")
ASKS_ON = re.compile(rf"(?:(?:in|on|at|by|to|for|from|with|about|since|until) )?{WH}\b|{BEGINS.pattern}")
BELOW = re.compile(r"(?<!is )(?<!'s )(?<!are )\b(?:in|into|under|next to) (?:the |this |that )?(?:cell|box|field|row|column|line|doc\w*|sheet|table|file)s? (?:below|above|here|beside|underneath|on the (?:right|left))\b|\b(?:in|into) [a-z]{1,2}\d+$")


def asks(said):
    """Is this one sentence a question that wants an answer and nothing else?"""
    text = " ".join(said.casefold().replace("\u2019", "'").split()).strip(" .?!\"'\u201c\u201d")
    text = LEADS.sub("", text, count=1) if LEADS.match(text) else text
    told = TELLS.match(text)
    if told:
        text = text[told.end():]
    if not text or ORDERS.search(text) or not (told and re.match(r"(?:if|whether)\b", text) or BEGINS.match(text)):
        return False
    if not told and not said.rstrip(" \"'\u201d)").endswith("?") and re.match(rf"(?:{WH}) (?:i|we|you|he|she|they|it|the|this|that|my|your)\b", text):
        return False                            # "when the build is done push it", "what I want is bold"
    if any(not ASKS_ON.match(text, m.end()) for m in IF_SO.finditer(text)):
        return False                            # "is the build done and if so run the game"
    rest = PARTS.split(text)[1:]
    if any(p.strip() and not GOES_ON.match(p.strip()) for p in rest) or BELOW.search(text):
        return False                            # "how many are there, note it down in B2": it begins like nothing that a question goes on with
    return not any(words.has_order(p) or words.has_change(p) for p in rest if p.strip())


def only(goal, talk=()):
    """Do his present words ask, all of them, and order nothing? talk: a question as the answer to one of ours may choose something: "is it the red one?" """
    if tongue.code != "en" or not goal or len(goal) > 600:
        return False
    said = [s for s in re.split(r"(?<=[.!?\u2026])\s+|\n+", goal.strip()) if re.search(r"\w", s)]
    said = [s for s in said if not LEADS.fullmatch(" ".join(words.clean(s)) + " ")]
    if not said or not all(map(asks, said)):
        return False
    before = next((t for t in reversed(list(talk)) if isinstance(t, str) and t.startswith("assistant: ")), "")
    return not before.rstrip().endswith("?") or bool(re.match(WH + r"\b", LEADS.sub("", " ".join(words.clean(said[0])), count=1)))
