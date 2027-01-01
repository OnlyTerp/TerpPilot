"""His orders from before are over.

"Save these prices as a table", and the brain first carried out the question that was still open about notes.txt. A new order closes what the
one before it left open. What was said stays known, so that "the same for April", "no, the other one" and "the notes thing from before" are
understood, but none of it is an order any more.

    told    what the brain hears of the orders before this one
    left    the step belongs to one of those and not to this one, so it is left. A question of his is looked at in onlyasked.py

This only takes steps away. In memory for half an hour, and never the words of something private.
"""
import json
import re
import time

import onejob
import privacy
import tongue
import words

KEEP, LASTS = 6, 1800               # orders, seconds
OVER = {"done", "answer", "think", "unverified", "unproven"}
WHY = dict(ask="you asked him something, and he went on to something else", stopped="he stopped it", declined="he said no", fail="it did not work", error="it did not work")
SAME = {"list", "row", "column", "line", "file", "folder", "page", "window", "text", "word", "document", "table", "sheet", "tab", "app", "new", "named", "called", "end", "top", "bottom", "txt", "docx", "xlsx", "csv", "com", "www", "http", "https", "same", "thing", "one"}
WRITES = re.compile(r"(?i)\b(?:add|put|set|chang\w*|replac\w*|write|rewrit\w*|insert|delet\w*|remov\w*|clear|eras\w*|renam\w*|mov\w*|copy|past\w*|send|repl\w+|forward|post|publish|creat\w*|mak\w*|edit|fill|fix|correct|updat\w*|enter|type|append|note|remind\w*|schedul\w*|sav\w*|mark|tick|untick|order|book|pay|buy|e?mail|message|tell|ask|remember|remind)\b")
# He speaks of what was before. "It" and "that" only where nothing in these words can be meant: "open the list and add milk to it" is an order of its own
BACK = re.compile(r"(?i)\b(?:(?:the |do |did )?same|again|also|too|as well|another|others?|else|instead|likewise|ditto|before|earlier|previous(?:ly)?|last (?:time|one|thing)|a (?:minute|moment|while) ago|back|continue|resume|(?:go|carry|move) on|keep going|go ahead|after all|undo|redo|retry|try|"
                  r"once more|never ?mind|(?:what|how) about|both|the (?:first|second|third|fourth|last|next|old|rest|remaining)(?: one)?$|(?:the|that|this|which|\w+(?:st|nd|rd|th|er)) ones?|still|finish)\b")
POINTS = re.compile(r"(?i)\b(?:it|them|those|he|she|her|him|they|that(?! (?:my|your|our|his|her|their|the|an?|i|i'm|we|you|he|she|it|they|there|says|is|are|has|have)\b)|this(?! \w)|these(?! \w))\b")
BEGINS = re.compile(r"(?i)^\W*(?:and|or|but|no|not|yes|yeah|yep|actually|wait|sorry|ok(?:ay)?,? (?:do|then)|use|take the|(?:look|search|check) (?:in|under|inside|at)|for|with|in|on|to|from)\b")
REPEATS = re.compile(r"(?i)\b(?:again|repeat|redo|retry|try|once more|one more|another|undo|restore|back)\b")
HERE = re.compile(r"(?i)\b(?:this|here)\b")
EXTENDS = re.compile(r"(?i)\b(?:same|too|also|as well|likewise|ditto|and (?:now )?(?:for|the)|next)\b")          # "the same for April" wants something new. "No, make it fifteen" may well need the old step once more
CORRECTS = re.compile(r"(?i)^\W*(?:(?:oh|ah|sorry|wait|hm+)\W+)*(?:no|nope|not|actually|wrong)\b|\b(?:instead|wrong|rather|not that|make (?:it|that|the))\b")
FAR = re.compile(r"(?i)\b(?:before|earlier|previous(?:ly)?|ago|last time|back|again|still|finish|after all|undo|redo|retry|try|once more|resume|continue|old|the first|never ?mind)\b")          # not only the last one
CLAUSE = re.compile(r"(?i)[.,;:!?]\s|\b(?:and|then)\b")
FIELDS = ("text", "value", "new", "name", "title", "to", "for", "note", "path", "command", "item", "items", "words", "app", "url", "file", "target", "request", "ask", "at", "rows", "subject", "body")
READS = {"status", "waiting", "read", "more", "find", "recent", "list", "show", "check", "where", "timers", "tell", "missed"}
WORK = {"timer", "remember", "forget", "list", "habit", "event", "mail", "chat", "agent", "work", "pin", "feedback", "tool"}


def marks(text):
    """The words that tell one order from another, each as its stem, and the numbers."""
    out = set()
    for w in re.findall(r"\d+|[^\W\d_]+", str(text or "").casefold()):
        w = words.DIGITS.get(w, w) if w != "one" else w
        if w.isdigit():
            out.add(w)
        elif len(w) > 2 and w not in onejob.SMALL and w not in onejob.VERBS and w not in words.SMALL and (stem := w[:-1] if w.endswith("s") and len(w) > 3 else w) not in SAME:
            out.add(stem[:6])
    return out


def back(goal, talk=()):
    """Do his words lean on what was before?"""
    said = str(goal or "").strip()
    if any(isinstance(t, str) and t.startswith("note: He goes on") for t in list(talk)[-3:]) or not marks(said):
        return True
    first = next((p for p in CLAUSE.split(re.sub(r"(?i)^\W*(?:(?:now|ok|okay|so|please|then)\W+)+", "", said)) if p and p.strip()), said)
    return bool(BACK.search(said) or POINTS.search(first) or BEGINS.match(said) or not (words.has_order(said) or onejob.parts(said)) and not said.endswith("?") and len(said.split()) < 7)


MORE = {"play", "email", "remind", "book", "order", "buy", "remember", "launch", "use", "take", "choose", "pick", "look", "read", "forget", "stop", "count", "list", "scan", "render", "scale", "pause", "wake", "text", "ring", "schedule", "start", "turn", "summarize", "describe", "explain", "check", "dim", "lock", "keep", "leave", "empty", "duplicate"}
PICKS = re.compile(r"(?i)(?:use|open|switch to|go to|take|choose|pick|launch|select|go with|start|try|load)\b")
AT_IT = re.compile(r"(?i)[a-z]+(?: (?:out|up|on|down|with|to|off|for|in|into|back|over))? (?:(?:it|them)\b|(?:that|this|those|these|the same)(?: ones?)?(?=\W*$|[,.;:!]| (?:to|in|on|into|onto|from|for|as|at|with|under|over|up|down|out|off|back|by|there|here|now|first|and|instead|again|please)\b))")
TAKES = re.compile(r"(?i)(?:use|take|choose|pick|go with|try)\b")
PLACES = {"put", "save", "place", "store", "move", "set"}
WHETHER = re.compile(r"(?i)\b(?:should i|shall i|do you want|would you like|want me to|may i|can i)\b")
TELLS = re.compile(r"(?i)\b(?:just|tell|show|read|count|find|give|check|list|open|look)\b")
# "Unhide the wheels", "Forward Anna's message": no list has every verb
BIDS = re.compile(r"(?i)(?!(?:the|a|an|my|our|your|his|her|their|its|this|that|these|those|it|in|on|under|from|with|for|to|by|at|of|and|or|both|either|neither|all|some|any|no|not|yes|yeah|only|just|maybe|probably|whichever|whatever|whoever|because|since|like|about|after|before|between|over|near|next|behind|inside|"
                  r"is|are|was|were|has|have|had|i|we|you|he|she|they|there|here|same|one|two|three|as|so|than|then|via|until|within|without|around|above|below|outside|toward|towards|into|onto|if|when|where|which|who)\b)[a-z]{3,}(?<!ly)(?: (?:out|up|on|down|off))? (?:the|a|an|my|our|that|this|these|those|every|each|all|[A-Z][a-z]+'s)\b(?=.* .* )")
BUT = re.compile(r"(?i)(?:[.,;:!?]\s*|\s)(?:but|and|then|just|so)\s+(?:then |just |please )*([a-z']+)|[.;!?]\s+([a-z']+)|,\s*([a-z']+)")


def closes(said, asked):
    """Is this a whole order of its own, although a question of ours is open? Then he has gone on to that. Only what fits the question answers it: a name, a number, "the second one", "use the one in downloads", "put it on the desktop"."""
    if tongue.code != "en":
        return False
    text = onejob.LEAD.sub("", str(said or "")).strip()
    orders = lambda w: bool(w) and w.casefold() in onejob.VERBS | MORE | {"don't", "dont"}
    first = re.match(r"[A-Za-z']+", text)
    first = first[0].casefold() if first else ""
    no = first in ("don't", "dont", "never") or text.casefold().startswith("do not ")
    if not (no or orders(first) or words.has_order(text) or BIDS.match(text)):
        return False
    if WHETHER.search(str(asked)) and re.match(r"(?i)(?:yes|yeah|yep|sure)\b", text):
        return False                            # "yes, send them the updated invite"
    if set(words.clean(text)) - words.SMALL - words.FILLER <= set(words.clean(str(asked))):
        return False                            # "make the copy", in the very words of the question
    more = any(orders(next(filter(None, m.groups()), "")) for m in BUT.finditer(text))         # "open the holiday budget and tell me the total"
    if (no or first in ("leave", "keep")) and WHETHER.search(str(asked)) and not TELLS.search(text):
        return False                            # "should I overwrite them?" "Keep the old ones and put the new ones next to them"
    if no or first in ("leave", "keep", "forget"):
        return more
    if not more and (TAKES.match(text) or re.match(r"(?i)[a-z]+ the ones? (?:who|that|which|called|named|with|from|in|on|at|for|of|by|you|i|we)\b", text)):
        return False
    if AT_IT.match(text) and not (more and PICKS.match(text)):
        return False
    if PICKS.match(text) and not more and re.match(r"(?i)[a-z]+ (?:the|that|this|my) (?:\w+ ){0,2}ones?\b", text):
        return False                            # "use the red one"
    clause = CLAUSE.split(re.sub(r"\b([A-Z][a-z]{0,2})\. ", r"\1 ", text))[0]
    content = lambda t: {(w[:-1] if w.endswith("s") else w)[:6] for w in words.clean(str(t)) if (len(w) > 2 or w.isdigit()) and w not in words.SMALL | words.FILLER | onejob.SMALL | {"which", "should", "where", "when", "who", "how", "want"}}          # also "the duplicate" and "the copy", which are orders elsewhere
    about, his = content(asked), content(clause) - {first[:6], first.rstrip("s")[:6]}
    if first in words.clean(str(asked)) and his and his <= about:
        return False                            # "which copy should I move?" "Move the duplicate, and leave the original where it is"
    if his and his <= about:                    # it says one of the things that he was asked about
        return more or first in ("delete", "remove", "close", "clear", "empty")
    placing = first in PLACES and len(his & about) > 1 and bool(PLACES & set(words.clean(str(asked))) or re.search(r"(?i)\bwhere\b|\bsaved\b", str(asked)))
    return more or not (PICKS.match(text) and his & about or placing)


def same(old, goal):
    """Said again, or gone on with: that is one order. "April too" twice is two."""
    return bool(old) and goal.startswith(old) and not back(old)


def payload(step, window):
    """What the step would put, change or open, without what stands there already."""
    do, rows = step.get("do"), getattr(window, "rows", None) or {}
    row = rows.get(step.get("id")) if isinstance(step.get("id"), int) else None
    if do in ("set", "type"):
        was = str((row or {}).get("value") or "") if do == "set" else ""
        now = step.get("value", step.get("text"))
        return (marks(now) - marks(was)) or ({"-" + x for x in marks(was) - marks(now)} if not step.get("add") else set()) if isinstance(now, (str, int, float)) and not isinstance(now, bool) else set()
    if do == "file" and step.get("act") == "change":
        return marks(step.get("new")) ^ marks(step.get("old"))
    if do in ("click", "point", "menu"):
        path = step.get("path") or ""
        if do == "menu" and path and isinstance(path, (list, tuple)):           # all but its first word: every order that goes through Options shares that one. "Users, Bob, Delete" is about Bob
            return marks(" ".join(map(str, path[1:] or path)))
        return marks(f"{(row or {}).get('label') or ''} {step.get('name') or ''} {step.get('target') or ''} {path}")
    if do == "timer":
        long = sum(step[k] * n for k, n in (("hours", 60), ("minutes", 1), ("seconds", 1 / 60)) if isinstance(step.get(k), (int, float)))
        return marks(f"{step.get('for') or ''} {step.get('cancel') or ''} {step.get('at') or ''} {round(long) or ''}")
    if do == "file" and step.get("text"):
        return marks(step["text"])
    return marks(" ".join(json.dumps(step[k], ensure_ascii=False) if isinstance(step[k], (list, dict)) else str(step[k]) for k in FIELDS if step.get(k) not in (None, "", True)))


def file_of(step, window):
    """The file it goes to, if that is not the one in front of him."""
    path = step.get("path") if step.get("do") == "file" else step.get("file") if step.get("do") == "write" else None
    return marks(re.split(r"[\\/]", path)[-1]) - marks(getattr(window, "title", "")) if isinstance(path, str) else set()


def place(step, window):
    """Where it goes: the file, or the window with its box."""
    do = step.get("do")
    if do in ("set", "type", "click", "menu", "point"):
        row = (getattr(window, "rows", None) or {}).get(step.get("id")) or {}
        return do in ("set", "type") and "write" or do, (getattr(window, "at", None) or {}).get("window_id"), row.get("label") if do != "type" else None
    if do == "timer" and step.get("cancel"):
        return do, "cancel", ""
    return do, str(step.get("act") or ""), str(step.get("path") or step.get("list") or "").casefold()


def heavy(step, window):
    """Does it change, make or send something? Opening and looking is light."""
    import ledger
    import settled
    do, act = step.get("do"), str(step.get("act") or "").casefold()
    row = (getattr(window, "rows", None) or {}).get(step.get("id")) if isinstance(step.get("id"), int) else None
    return bool(do in ("set", "type") or settled.changes(step) or do in WORK and act not in READS or ledger.commits(step, row))


class Orders:
    def __init__(self):
        self.rows, self.now, self.warned = [], [], set()

    def forget(self):
        self.__init__()

    def begin(self):
        self.now, self.warned = [], set()

    def note(self, goal, status, private=False, steps=(), window=None):
        """An order is over. steps: also those that needed no model."""
        self.now += [(place(s, window), payload(s, window)) for s in steps if isinstance(s, dict) and s.get("do") not in ("set", "type") and heavy(s, window)]
        goal = "" if private else " ".join(str(goal or "").split())
        if any(isinstance(s, dict) and s.get("do") == "undo" for s in steps) and (last := next((r for r in reversed(self.rows) if r["tried"] and r["status"] in OVER), None)):
            last["tried"] = []                  # that was taken back, so doing it is no second time
        self.rows = [r for r in self.rows if not same(r["goal"], goal)][1 - KEEP:]
        his = marks(goal) | (self.rows[-1]["his"] if self.rows and goal and back(goal) else set())         # "the same for April" is about what the last one was about
        self.rows.append(dict(goal=goal, his=his, status=status, tried=[] if private else self.now, at=time.monotonic(),
                              where=(str(getattr(window, "app", "") or ""), str(getattr(window, "title", "") or ""), str(getattr(window, "url", "") or ""))))
        self.begin()

    def before(self, goal):
        """Those that are not this one, without what he has made private since."""
        goal, now = " ".join(str(goal or "").split()), time.monotonic()
        return [r for r in self.rows if not privacy.names.hides(*r["where"]) and now - r["at"] < LASTS and not same(r["goal"], goal)]

    def told(self, goal):
        rows = self.before(goal)
        if not rows:
            return ""
        lost = [f"{json.dumps(r['goal'][:140], ensure_ascii=False)} ({WHY.get(r['status'], 'not done')})" for r in rows if r["goal"] and r["status"] not in OVER][-3:]
        return ("\nOnly Goal is to be done now. Every order before it is over: what was done stays as it is, and what was not done is not wanted any more" + (": " + "; ".join(lost) if lost else "") +
                '. What was said before is there to understand Goal, such as "it", "the same for April", "the other one" or "go on". Do nothing else of it, and do not ask about it.' +
                (" If Goal is his answer to the question you asked last, go on with that order." if rows[-1]["status"] == "ask" else ""))

    def left(self, step, window, goal, talk=()):
        """Why this step is left, for the brain, or nothing."""
        if str(step.get("act") or "").casefold() in READS and not step.get("open") or step.get("do") in ("look", "done", "ask", "fail", "answer", "think", "more", "scroll", "key", "undo", "window", "tab") or tongue.code != "en" or not isinstance(goal, str) or not goal:
            return ""
        p, much = payload(step, window), heavy(step, window)
        if HERE.search(goal) and WRITES.search(goal):           # "fill in this form": the name of what he points at is the planner's to say, whoever named it before
            p = p - marks(f"{getattr(window, 'title', '')} {step.get('file') or ''}")
        at, file = place(step, window), file_of(step, window)
        rows = self.before(goal)
        if rows and (p or file):
            own, leans, repeats, far = marks(goal), back(goal, talk), REPEATS.search(goal) or not EXTENDS.search(goal) or CORRECTS.search(goal), FAR.search(goal)
            near = marks(rows[-1]["goal"]).union(*(q for _, q in rows[-1]["tried"]))
            if leans and p & own and p - own <= near:
                rows = []                       # what the last one was about, with what he has just named: "the same for April"
            for n, r in enumerate(rows):
                his, last = r["his"], n == len(rows) - 1
                if (p & own or not (BACK.search(goal) or BEGINS.match(goal))) and r["goal"].casefold() == " ".join(goal.split()).casefold():
                    continue                    # the same order once more, word for word: "delete the one about the bike" in another mailbox
                again = much and p and not p <= own and any(at == where and len(p & q) >= .8 * len(p) for where, q in r["tried"])
                if leans and (last or far and (his & own or not own) or len(his & own) > 1) and (repeats or p & own or not again or r["status"] not in OVER):
                    continue                    # his words lean on that one
                strange = 2 * len(p & (his - own)) - len(p)         # more than half of it only stands in the order from before
                rest = r["status"] not in OVER and (WRITES.search(r["goal"]) or back(r["goal"])) and (p and (strange >= bool(p & own) or p <= his and not p <= own) or not p & own and file & his and not file & own)
                key = json.dumps(at, default=str)
                if again or rest and (much or key not in self.warned):
                    self.warned.add(key)
                    return (f"that belongs to an order from before, {json.dumps(r['goal'][:140], ensure_ascii=False)}, and that one is over. This step was left. Do only what Goal says. "
                            + ("If Goal cannot be done without it, end with ask" if much else "If Goal needs it, write the step again"))
        if much and p:
            self.now.append((at, p))
        return ""
