"""Conversational edges of a quick command. Input to bare and itself: lower-case words.
Names, literal payloads, conditions, decisions and irreversible actions are not filler.
"""
from functools import lru_cache
import re


START = re.compile(r"^(?:(?:hey|hi|okay|ok|alright|all right|cool|perfect|nice|great|now|and|then|so|yo|please|terp ?pilot|terp|just|also|here|man|bro|dude|actually|uh|um|uhm|erm|er|hmm|oh|well|"
                   r"thanks|thank you|gotcha|got it|sorry|my bad|like(?= (?:can|could|just|uh|um|go|open|close|click|play|search|scroll|refresh|reload|pause|start|keep|turn|show)\b)|"
                   r"no(?! (?:cookies?|alarms?|reminders?|timers?)\b)|yeah|yep|yes|can you|could you|would you|will you|i want you to|i need you to|i want to|let's|lets|go ahead and|try to|try and) )+")
# "Fire, can you open ...": glad about the last thing, and then the next one. Only in front of "can you", because "fire up Chrome" and "good news" begin that way too.
# The name of an agent in that place is somebody he talks to, so only these words count
GLAD = re.compile(r"(?i)^\W*(?:(?:that's |that is |that was )?(?:fire|lit|dope|sick|sweet|awesome|amazing|beautiful|brilliant|good|very good|good job|good stuff|bet|wow|damn|love (?:it|that)|nice one|well done))\b\W+(?=(?:can|could|would|will) you\b)")
# "Open Claude for me, the desktop app": what kind of thing it is, said behind the name
APPOSED = re.compile(r"(?i)\b((?:open(?: up)?|launch|start|bring up|pull up|show me|switch to|go to) (?!(?:the|a|an|my|this|that|these|those) .*(?:one|version)\b)(?!(?:the|a|an|my) (?:desktop|windows|installed) )[^,.!?;]+?)(?: for me)?(?: please)?[,.]? (?:the|its) (?:desktop|windows|installed|native) (?:app|version|program|one)(?= (?:please|thanks)\b|\W*$)")
END = re.compile(r"(?: (?:it's a (?:web ?)?site|the (?:web ?)?site|please|(?<=please )(?:my )?dear|(?<=thank you )dear|too|as well|for me|for now|now|right now|real quick|quickly|thanks|thank you|bro|man|dude|terp ?pilot|terp|on (?:the|this|that) (?:page|screen|site|website)|"
                 r"if you (?:can|could|don't mind|would)|if possible|(?:thank you|thanks) (?:so much|a lot)|(?:please|thank you|thanks) (?:love|honey)|thanks dear|(?:can|could|will|would) you|real fast|mate|buddy|"
                 r"(?<!^click )(?<!^press )(?<!^tap )(?<!^hit )(?:in|on) (?:the|my|that) (?:\w+ )?tab|(?:it's|its|that's|thats) (?:already )?open|there(?:'s| is) already (?:(?:a|one) (?:tab )?open|a tab)|(?:in|on|from|using|with) (?:google )?chrome|(?:in|on|from|using) (?:the|my) browser|on here|right there|over there|there|up there))+$")

MASKED = [(re.compile(p, re.I), w) for p, w in ((r"\bs(?:h?\*+t?|h\*+)(?!\w)", "shit"), (r"\bf\*+(?:k|c?king|ing|in'?)?(?!\w)", "fucking"), (r"\bb\*+h?(?!\w)", "bitch"))]         # as the voice services write them
SWEARS = re.compile(r"\b(?:(?:mother ?)?fuck(?:ing|in|in')|fucken|god ?damn(?:ed)?|goddam|damned|damn|freaking|freakin|frickin|friggin|fricking|bloody|(?<=\w )ass)\b (?=(?!by\b)\w)")
DECISION = re.compile(r"\b(?:no|yes|nah|never|don['’]?t|not|wait|later|when|if)\b", re.I)
FRONT = re.compile(r"^(?:(?:kindly|bruh|hell yeah|fuck yeah|do me a favou?r and|go on and|for the love of god|for me|real quick|i wanna|i(?:'m|m| am) (?:gonna|going to) need you to) )+")
BACK = re.compile(r"(?: (?:honey|okay|ok|bruh|my guy|yo|for us|lol|haha))+$")
KEEP = re.compile(r'''["“”«»]|\b(?:no|nah|never|not|don'?t|wait|later|tomorrow|tonight|when|until|unless|if|except|yes|confirm|ok to|cancel|stop|send|post|reply|buy|pay|purchase|order|delete|erase|remove|empty|publish|submit|close|quit|restart|reboot|shut ?down|power|turn off|force|approve|allow|type|write|dictate|spell|say|tell|message|rename|named|called|find|search|google|look up|play|watch|listen to)\b''', re.I)
COMMAND = re.compile(r"(?:open|show|see|go|scroll|turn|mute|unmute|pause|resume|rewind|skip|next|previous|change|volume|lower|raise|make|sort|unzip|unpack|extract|copy|paste|select|mark|highlight|press|check|tick|click|start|switch|undo|free|walk|take|guide|refresh|reload|put)\b")
OBJECT = re.compile(r"(open|unzip|unpack|extract|copy|paste|show|turn|put|start|rewind|resume|pause|mute|unmute|skip|scroll|make|move|bring) "
                    r"(?:dat|(?:this|that|dat|dis) (?:shit|crap|bitch|bad boy|thing|stuff|mother ?fucker|fucker|sucker|mf))"
                    r"( (?:up|down|over|back|louder|quieter|on|off|here|again|to \d+(?: percent)?))?")


@lru_cache(128)
def masked(text):
    if "*" in text and not KEEP.search(text):
        for pattern, word in MASKED:
            text = pattern.sub(word, text)
    return text


@lru_cache(128)
def bare(text):
    """Additional everyday wording only when the remaining words still make a command."""
    body = FRONT.sub("", text)
    if not COMMAND.match(body) or KEEP.search(text):
        return text
    short = BACK.sub("", body)
    if body.startswith(("click ", "press ", "check ", "tick ", "open ")) and not short.endswith((" tab", " button", " box", " it", " key")):
        return body
    body = short
    # Never strip a strong adjective from an arbitrary name, e.g. a file or a tab.
    if body.startswith(("open ", "show ", "click ", "see ", "press ")):
        if not re.fullmatch(r"\w+ (?:(?:this|that|the|my) )?\w+ (?:file|folder|tab|one|thing|shit|it)", body):
            return body
    return SWEARS.sub("", body)


@lru_cache(128)
def itself(text):
    """Only a whole object, never part of a name or a message."""
    if m := OBJECT.fullmatch(text):
        return m[1] + " it" + (m[2] or "")
    return text
