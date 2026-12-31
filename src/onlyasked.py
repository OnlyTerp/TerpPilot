"""A question changes nothing.

"What time is the meeting?", and the brain also wrote a change he had asked for some minutes before into the open file. Where his present words
only ask, a step that writes, moves, deletes or sends is left, and the brain is told to answer. An order from before is over then: it is neither
done nor asked about, and he says so if he still wants it.

"Can you make it bold?", "why don't you add a row" and "could you fix that?" only sound like questions. Whatever may be an order counts as one:
a step too many can be taken back, an order that is not carried out is worse. Only English is known well enough for this.
"""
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

WRITES = set("add put set change replace write rewrite redo insert delete remove clear erase rename move copy cut paste send reply forward post publish archive trash unsubscribe react mute commit push merge tag stash revert discard release "
             "close reopen approve comment create make new edit format sort fill fix convert crop resize color colour attach script key layers import repair schedule routine keep save tidy zip unzip swap mark pin like upload pull rebase accept decline cancel react status".split())
PARTS_THAT_WRITE = {"file", "git", "hub", "mail", "chat", "event", "list", "engine", "roblox", "blender", "editor", "code", "retouch", "pdf", "habit", "fill", "chore", "lift", "tidy"}
SHEETS = {"cells", "doc", "gsheet", "gdoc"}
LOOKS = {"read", "find", "count", "tally", "on", "do", "act", "ms", "aloud", "quiet", "all"}         # of a sheet or a text: without one of the others nothing is written
KEYS = re.compile(r"(?i)(?:shift\+)?(?:delete|del|backspace)|ctrl\+(?:v|x|s|d|h|shift\+k)|ctrl\+(?:delete|backspace)")
TEXTS = re.compile(r"(?i)(?:notepad(?:\+\+)?|wordpad|winword|excel|powerpnt|soffice(?:\.bin)?|scalc|swriter|simpress|code(?: - insiders)?|cursor|windsurf|sublime_text|obsidian|onenote|typora|notion|devenv|idea64|pycharm64|webstorm64|rider64)(?:\.exe|\.bin)*")
BOXES = re.compile(r"(?i)\b(?:search|find|address|filter|go to|command|name box|look up|query)\b")

# "What's the average of B, stick it in C1": whatever is done with it, in words that nobody can list
WITH_IT = re.compile(r"(?:(?:please|just|now|go|quickly) )*(?!(?:is|was|are|were|does|did|do|has|had|have|of|in|on|at|for|about|with|like|if|because|since|so|than|as|by|from|to|not|all|only|like)\b)[a-z]+(?: (?:up|down|out|in))? (?:it|that|this|them|those|these)\b")

# What a question goes on with behind a comma or an "and". Anything else there may be the verb of an order
GOES_ON = re.compile(rf"(?:{WH}|{AUX}|do|does|{WHOM.replace('|' + chr(92) + 'w+)', ')')}|me|us|him|them|in|on|at|of|for|from|with|without|by|to|about|before|after|since|until|between|under|over|near|if|whether|because|than|as|not|only|even|still|really|exactly|\w+ly|today|tomorrow|yesterday|now|\d\S*|(?!embed)\w\w+[^\We]ed (?:to|by|for|with|from)|"
                     rf"[\w'-]+$)(?:\W|$)")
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
    rest = PARTS.split(text)[1:]
    if any(p.strip() and not GOES_ON.match(p.strip()) for p in rest) or BELOW.search(text):
        return False                            # "how many are there, note it down in B2": it begins like nothing that a question goes on with
    return not any(words.has_order(p) or words.has_change(p) or WITH_IT.match(p.strip()) for p in rest if p.strip())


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


def writes(step, window):
    """Does this step write, move, delete or send something of his? Pressing and going somewhere is looked at where it is done, and a search box or a calculator is there to be written into."""
    do, act = step.get("do"), str(step.get("act") or "").casefold().split(" ")[0]
    if do in SHEETS:
        return bool({k for k in step if not k.startswith("_")} - LOOKS)
    if do == "sys":
        return act == "tidy" or act == "file" and str(step.get("how") or "open").casefold() in WRITES
    if do in PARTS_THAT_WRITE:
        return act in WRITES or do == "habit" and act == "add"
    if do == "timer":
        return not step.get("cancel")
    rows = getattr(window, "rows", None) or {}
    if do in ("set", "type"):
        row = rows.get(step.get("id")) if do == "set" else next((r for r in rows.values() if r.get("focused")), None)
        return bool(row) and row.get("role") in ("Edit", "Document") and not BOXES.search(str(row.get("label") or "")) and text_of_his(window, row)
    if do == "key":
        row = next((r for r in rows.values() if r.get("focused")), None)
        return bool(KEYS.fullmatch(str(step.get("keys") or "").replace(" ", "")) and row and text_of_his(window, row))
    return False


def text_of_his(window, row):
    """A document, a note or a source file: what stands there is his work."""
    return bool(row.get("role") == "Document" and not hasattr(window, "tap") or TEXTS.fullmatch(getattr(window, "app", "") or "") or hasattr(window, "tap") and row.get("value") and "\n" in str(row["value"]))


def left(goal, talk, step, window):
    """Why this step is left, for the brain, or nothing."""
    if not writes(step, window) or not only(goal, talk):
        return ""
    return ("he only asked something, so nothing is changed, moved or sent for it, and this step was left. Answer his question and nothing else. An order from before is over: "
            "do not carry it out and do not ask about it; he says so if he still wants it")
