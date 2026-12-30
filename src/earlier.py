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
SAME = {"list", "row", "column", "line", "file", "folder", "page", "window", "text", "word", "document", "table", "sheet", "tab", "app", "new", "named", "called", "end", "top", "bottom", "txt", "docx", "xlsx", "csv", "com", "www", "http", "https"}
WRITES = re.compile(r"(?i)\b(?:add|put|set|chang\w*|replac\w*|write|rewrit\w*|insert|delet\w*|remov\w*|clear|eras\w*|renam\w*|mov\w*|copy|past\w*|send|repl\w+|forward|post|publish|creat\w*|mak\w*|edit|fill|fix|correct|updat\w*|enter|type|append|note|remind\w*|schedul\w*|sav\w*|mark|tick|untick|order|book|pay|buy|e?mail|message|tell|ask|remember|remind)\b")
# He speaks of what was before. "It" and "that" only where nothing in these words can be meant: "open the list and add milk to it" is an order of its own
BACK = re.compile(r"(?i)\b(?:(?:the |do |did )?same|again|also|too|as well|another|others?|else|instead|likewise|ditto|before|earlier|previous(?:ly)?|last (?:time|one|thing)|a (?:minute|moment|while) ago|back|continue|resume|(?:go|carry|move) on|keep going|go ahead|after all|undo|redo|retry|try|"
                  r"once more|never ?mind|(?:what|how) about|both|the (?:first|second|third|fourth|last|next|old|rest|remaining)(?: one)?$|(?:the|that|this|which|\w+(?:st|nd|rd|th|er)) ones?|still|finish)\b")
POINTS = re.compile(r"(?i)\b(?:it|them|those|he|she|her|him|they|that(?! (?:my|your|our|his|her|their|the|an?|i|i'm|we|you|he|she|it|they|there|says|is|are|has|have)\b)|this(?! \w)|these(?! \w))\b")
BEGINS = re.compile(r"(?i)^\W*(?:and|or|but|no|not|yes|yeah|yep|actually|wait|sorry|ok(?:ay)?,? (?:do|then)|use|take the|(?:look|search|check) (?:in|under|inside|at)|for|with|in|on|to|from)\b")
REPEATS = re.compile(r"(?i)\b(?:again|repeat|redo|retry|try|once more|one more|another|undo|restore|back)\b")
FAR = re.compile(r"(?i)\b(?:before|earlier|previous(?:ly)?|ago|last time|back|again|still|finish|after all|undo|redo|retry|try|once more|resume|continue|old|the first|never ?mind)\b")          # not only the last one
CLAUSE = re.compile(r"(?i)[.,;:!?]\s|\b(?:and|then)\b")
FIELDS = ("text", "value", "new", "name", "title", "to", "for", "note", "path", "command", "item", "items", "words", "app", "url", "file", "target", "request", "ask", "at", "rows", "subject", "body")
READS = {"status", "waiting", "read", "more", "find", "list", "show", "check", "where", "timers", "tell", "missed"}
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
        return (marks(now) - marks(was)) or (marks(was) - marks(now) if not step.get("add") else set()) if isinstance(now, (str, int, float)) and not isinstance(now, bool) else set()
    if do == "file" and step.get("act") == "change":
        return marks(step.get("new")) ^ marks(step.get("old"))
    if do in ("click", "point", "menu"):
        return marks(f"{(row or {}).get('label') or ''} {step.get('name') or ''} {step.get('target') or ''} {step.get('path') or ''}")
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
        if step.get("do") in ("look", "done", "ask", "fail", "answer", "think", "more", "scroll", "key", "undo", "window", "tab") or tongue.code != "en" or not isinstance(goal, str) or not goal:
            return ""
        p, much = payload(step, window), heavy(step, window)
        at, file = place(step, window), file_of(step, window)
        rows = self.before(goal)
        if rows and (p or file):
            own, leans, repeats, far = marks(goal), back(goal, talk), REPEATS.search(goal), FAR.search(goal)
            near = marks(rows[-1]["goal"]).union(*(q for _, q in rows[-1]["tried"]))
            if leans and p & own and p - own <= near:
                rows = []                       # what the last one was about, with what he has just named: "the same for April"
            for n, r in enumerate(rows):
                his, last = r["his"], n == len(rows) - 1
                again = much and p and not p <= own and any(at == where and len(p & q) >= .8 * len(p) for where, q in r["tried"])
                if leans and (last or far and (his & own or not own)) and (repeats or p & own or not again or r["status"] not in OVER):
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
