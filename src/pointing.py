"""One short-lived list per call host. Names are data; only the user's words choose an action.

Add-ons publish the order actually shown, not their internal search order. They keep
responsibility for checking the live target and asking before doing anything. A Pick's
binding isn't a dict field: it can't be supplied by a model, or serialized in a log.
"""
import os
import re
import time
from dataclasses import dataclass, field

import words


@dataclass
class Shown:
    kind: str
    names: tuple
    keys: tuple
    until: float
    hwnd: object = None
    url: str = ""
    focus: int | None = None
    verb: str = ""
    asking: tuple = ()
    view: tuple = ()
    made: float = field(default_factory=time.time)
    token: object = field(default_factory=object)


class Pick(dict):
    """An ordinary add-on step, bound to the list it was made from."""
    token = None


class Question(Pick):
    def present(self, host):
        # quick() is also called on partial speech. Only an actual question can bind an answer.
        if (s := current(host)) and s.token is self.token:
            s.asking = self.verb, self.indices
            host.s.hush = True
        return self["say"]


def current(host):
    s = getattr(host, "_pointing", None)
    if isinstance(s, Shown):
        if time.monotonic() < s.until:
            return s
        drop(host)


def drop(host):
    """The list is over. The parts go by their own memory again, as when there never was one. After something private it stays None instead: see Host.private."""
    if getattr(host, "_pointing", None):
        del host._pointing


def newer(host, s):
    """An agent he was told of after this list: "open it" is that one then."""
    a = host.addons.get("agents")
    return bool(a and hasattr(a, "lately") and a.lately(opening=True) and (s.kind == "files" or a.told_of()[0] > s.made))


def answering(host, *kinds):
    return bool((s := current(host)) and s.asking and s.kind in kinds)


def active(host, kind):
    """Also let parts with no published list use their own non-list shortcuts."""
    if not hasattr(host, "_pointing"):
        return True
    return bool((s := current(host)) and s.kind == kind)


def local(host):
    return not (getattr(host, "by_phone", False) or getattr(getattr(host, "terppilot", None), "guest", None)
                or getattr(getattr(host, "s", None), "pending", None) is not None)


def show(host, kind, rows, *, window=None, hwnd=None, seconds=90, focus=None, verb=""):
    if not host or not local(host):
        return
    pairs = tuple(rows)
    if not pairs:
        host._pointing = None
        return
    if window is not None:
        hwnd = (getattr(window, "at", None) or {}).get("window_id")
    keys, names = zip(*pairs)
    host._pointing = Shown(kind, names, keys, time.monotonic() + seconds, hwnd, getattr(window, "url", "") or "", focus, verb)


def private(host, step):
    # A new private request forgets the last list. A pick from the private
    # list itself still needs that binding for the check just before use.
    if isinstance(step, Pick):
        host.s.hush = True
    else:
        host.private()


def row_key(row):
    return (row.get("id"), row["role"], row["label"], row.get("value") or "") if row else None


def layout(window):
    return tuple((row_key(r), r.get("at")) for r in window.rows.values() if r["role"] in ("Hyperlink", "ListItem", "DataItem"))


def page(host, window, rows, focus=None):
    show(host, "page", ((row_key(row), title) for row, title in rows), window=window, focus=focus, verb="open")
    if focus is not None and local(host) and (s := current(host)):
        # He saw this list rather than hearing it. Recount after a scroll or inserted row,
        # even when the old third item still happens to be in the window.
        s.view = layout(window)


def stamp(path):
    try:
        st = os.stat(path)
        return st.st_dev, st.st_ino, st.st_mtime_ns, st.st_size
    except OSError:
        return None


def files(host, paths):
    # Every part that finds, makes or saves a file assigns System.found.
    show(host, "files", (((str(p), stamp(p)), os.path.basename(p)) for p in paths[:8]), seconds=45)


def check(host, step, window=None):
    """Repeat at dispatch, including after waiting for permission. Never re-index a newer list."""
    from pc import Trouble
    if not isinstance(step, Pick) or step.token is None:
        return
    s = current(host)
    if not s or s.token is not step.token or not local(host) or not here(s, window):
        raise Trouble("That list changed or expired. Ask me for the list again.")
    key = s.keys[step.index]
    if s.kind == "files":
        p, was = key
        found = host.addons["system"].found
        if step.index >= len(found) or str(found[step.index]) != p or not was or stamp(p) != was:
            raise Trouble("That file changed or is gone. Ask me to find it again.")
    return key


def used(host, step, hwnd=None, came=None):
    """came: what came of it. Where nobody saw a window yet, that is not the one he has open."""
    if getattr(came, "status", "") != "unsure" and isinstance(step, Pick) and (s := current(host)) and s.token is step.token:
        s.focus, s.verb, s.asking = step.index, step.verb, ()
        if hwnd is not None:
            s.hwnd = hwnd


OWNERS = dict(jobs=("jobs", "habit"), files=("sys", "pick", "chore", "mail", "media", "obs", "papers", "pdf", "space", "pointed"), windows=("windowing",), rows=("menuing",), menu=("menuing",),
              headings=("headings",), choices=("field",), page=("listed", "results", "click", "trail"), play=("playit",), tabs=("tab",))


def noted(host, result):
    s = current(host)
    if not s or s.asking and result.get("status") == "ask":
        return
    steps = result.get("steps") or []
    if result.get("status") in ("stopped", "declined", "fail") or not any(x.get("do") in (*OWNERS[s.kind], "narrate") for x in steps):
        drop(host)


def here(s, window):
    return (s.hwnd is None or s.hwnd == (getattr(window, "at", None) or {}).get("window_id")) and (not s.url or s.url == getattr(window, "url", ""))


def still(s, window, matches):
    if s.view and not s.asking and s.view != layout(window):
        return False
    rows = {row_key(r) for r in (getattr(window, "rows", None) or {}).values()}
    return not rows or all(s.keys[i] in rows for i in matches)


# The verb is a closed vocabulary. Never interpolate a label into a command.
VERBS = {
    "go": r"(?:resume|continue|restart|unpause|carry on|go (?:on|ahead)|keep (?:going|working)|pick (?:back )?up|start|finish|proceed|work|move on|carry forward|tackle|run)(?: (?:again|working|back|up|on|with|to|from|where (?:we|you|i) left off))*",
    "forget": r"(?:forget(?: about)?|drop|ditch|dismiss|remove|skip|discard|scratch|cancel|clear|ignore|get rid of)",
    "again": r"(?:(?:do |repeat |apply )?(?:the |that )?same(?: thing| action| move| treatment| process| step)?(?: again)?|(?:do|repeat|apply) (?:that|it|this)(?: again)?|repeat|do|again|likewise|ditto)(?: (?:with|to|for|on|as for|using))?",
    "to": r"(?:go|switch|jump|take me|bring me|move|head|navigate|flip|hop|change|swap|switch me|return(?: focus)?|move focus|get me|get back|bounce|tab)(?: over| back)? (?:to|into)|focus(?: (?:back )?on)?|bring up|pull up|activate|switch|bring|pull",
    "open": r"open(?: (?:up|for me))?|show(?: me)?|follow|launch|bring to front|view|load(?: up)?|visit|pop open|let me see|check out|access|display|double click(?: on)?",
    "select": r"select|pick(?: out)?|choose|use|highlight|go (?:with|for)|take|mark|give me|i(?:'ll| will) (?:take|go with|pick)|i(?:'d like| want)|set (?:it )?to|opt for",
    "press": r"(?:click|tap|press|hit)(?: on)?", "read": r"read(?: out)?", "play": r"play|put on",
    "close": r"close|shut", "delete": r"delete", "attach": r"attach|upload|insert", "copy": r"copy",
}
VERB = re.compile("|".join(f"(?P<{k}>{v}) " for k, v in VERBS.items()))
ACTIONS = dict(jobs="go forget", files="open to play attach copy delete", windows="to open select close", rows="select open to press",
               menu="press select open to", headings="open to press read select", choices="select press", page="open to press select", play="play open select", tabs="open to select")
NOUN = dict(jobs="job task request project", files="file document doc pdf folder picture photo image", windows="window app application program", rows="row line file folder",
            menu="menu entry", headings="link hyperlink heading button section part table", choices="choice value selection", page="link result page listing", play="song video track", tabs="tab")
LEAD = re.compile(r"^(?:(?:sure|let us|(?:can|could|would|will) we|i'd like you to|kindly|right) )+")
TAIL = re.compile(r"(?: (?:instead|again|next|this time|to (?:the )?(?:front|foreground)|up front|into focus|back up|(?:from|on|in) (?:that|this|the|your) list|(?:that |which )?you (?:just )?(?:mentioned|listed|read(?: out)?|showed(?: me)?)))+$")
UNSAFE = re.compile(r"\b(?:don't|dont|not|no|never|nevermind|wait|stop|unless|if|maybe|instead of|rather than|but|or|and then|then (?:go|open|start|delete|send|forget|close))\b")
IT = {"it", "that", "this", "that one", "this one", "the same", "same", "same one", "current", "the one", "that one there", "that one again"}
REPEAT = re.compile(r"^(?:and|also|now|next|then|how about|what about) | (?:too|as well|next|also|instead|this time|please)$")
LABEL = re.compile(r"""(?<=\s)["'“‘]([\w.-]+(?: [\w.-]+){0,3})["'”’](?=$|[\s,.!?])""")
RECENT = re.compile(r"(?:the |that |this )?(?:same )?(?:one|item|thing|choice|option|task|job|file|window|link|row) (?:as (?:before|last time)|(?:that )?(?:you|we|i) (?:just )?(?:did|used|opened|picked|chose|selected|were (?:just )?(?:in|on)|was (?:just )?(?:in|on|working on)))")
PLACE = re.compile(r"\b(?:one|first|second|third|last|number|option|item|choice|window|link|row|other|final|top|bottom|middle|center|centre|former|latter|\d+(?:st|nd|rd|th)?)\b")


def clean(name):
    return " ".join(words.clean(str(name).replace("_", " ")))


def resolve(s, text, indices, *, single=False):
    """None: not about this list. Empty: a reference out of range. Otherwise all possible matches."""
    import course
    nouns = "(?:one|thing|item|entry|option|choice|slot|position|" + NOUN[s.kind].replace(" ", "|") + ")"
    at = s.focus if s.focus in indices else None
    # Keep side qualifiers for the page resolver (e.g. "in the right list").
    if scope := re.search(r" (?:from|on|in) (?:that|this|the|your) (\w+) list$", text):
        if scope[1].removesuffix("s") not in NOUN[s.kind].split():
            return None
        text = text[:scope.start()]
    if text in IT or RECENT.fullmatch(text) or re.fullmatch(rf"(?:this|that|the same) {nouns}", text):
        return (at,) if at is not None else indices
    x = re.sub(r"^(?:the |that |this |my |it's |that's |which is |i mean )?(?:very )?", "", text)
    if s.kind == "choices":
        x = re.sub(r"\bform (?=option|choice|entry|value)| (?:in|on) (?:this|the) form$", "", x)
    if s.kind == "jobs":
        x = re.sub(r"^(?:paused|unfinished|pending) | (?:that's paused|that (?:we|i) paused|back up)$", "", x)
    x = re.sub(rf"^(?:{nouns} (?:(?:that's|that is|that says|with|about|in|at|on|for) )?(?:(?:called|named|labelled|labeled|colou?red|marked(?: in)?) )?|(?:number|no) )", "", x)
    x = re.sub(r"^(?:(?:located|listed|shown|that was) )?(?:(?:at|in) (?:the )?)?(?:position|slot|spot|number) ", "", x)
    x = re.sub(r"^(?:listed|shown|that was) | (?:place|position|spot)$", "", x)
    x = re.sub(r"^(?:(?:right|directly|at|on|in|from|the|very) )+(?=(?:top|bottom|middle|end|center|centre)\b)", "", x)
    x = re.sub(r" (?:in (?:it|(?:its|the) (?:title|name|label|filename))|on it|colou?red|listed|shown|in line|of (?:this|that|the|your) list)$", "", x)
    if group := re.search(rf" of (?:(?:the|those|these) )?(two|three|\d+)(?: {nouns}s)?$", x):
        if course.number(group[1]) != len(indices):
            return ()
        x = x[:group.start()]
    x = re.sub(rf"(?: {nouns})?(?: (?:of (?:them|those|these)|in the list|on the list|down|up))?$", "", x)
    x = x.removeprefix("the ").removeprefix("number ")
    x = re.sub(r" (?:colou?red|colou?r|in colou?r)$", "", x)
    if x in ("other", "other one", "remaining", "opposite", "different", "another"):
        return tuple(i for i in indices if i != at) if len(indices) > 1 else ()
    if x in ("next", "previous", "following", "before", "after that", "before that"):
        if at is None:
            return indices if len(indices) > 1 else ()
        n = indices.index(at) + (-1 if x.startswith(("previous", "before")) else 1)
        return indices[n:n+1] if n >= 0 else ()
    if x in ("middle", "center", "centre"):
        return indices[(len(indices)-1)//2:len(indices)//2+1]
    if x in ("top", "topmost", "beginning", "first in line", "former"):
        return indices[:1]
    if x in ("last", "bottom", "bottommost", "final", "end", "latter"):
        return indices[-1:]
    if x in ("penultimate", "next to last", "before last", "before the last", "just before the last"):
        return indices[-2:-1]
    if m := re.fullmatch(r"(\w+)(?: one)?(?: (?:from (?:the )?(top|bottom|end)|to (last)|last))?", x):
        if (n := course.ORDINALS.get(m[1]) or course.number(m[1])) is not None:
            if not 1 <= n <= len(indices):
                return ()
            return (indices[-n if m[2] in ("bottom", "end") or m[3] or x.endswith(" last") else n - 1],)
    if not x or len(x) < 2 or x in ("all", "both", "any", "something", "everything", "these", "those", "ones"):
        return None
    names = [(i, clean(s.names[i])) for i in indices]
    exact = tuple(i for i, name in names if name == x or name == text)
    part = exact or tuple(i for i, name in names if f" {x} " in f" {name} ")
    if part or single:
        return part or None

    # Apposition: "the red one, the third job", "the last file Crystal".
    # Both halves must point to the same thing. Never drop unknown extra words.
    if len(text.split()) <= 16 and (s.kind != "jobs" or re.search(rf"\b(?:{nouns}|number|at|in)\b", text)):
        for split in re.finditer(" ", text):
            left, right = text[:split.start()], text[split.end():]
            if left in ("the", "this", "that", "a", "number", "one", "the one") or right in ("one", "item"):
                continue
            a = resolve(s, left, indices, single=True)
            if a is not None and (b := resolve(s, right, indices, single=True)) is not None:
                return tuple(i for i in a if i in b)
    return None


DOCUMENTS = {".txt", ".md", ".pdf", ".docx", ".xlsx", ".pptx", ".png", ".jpg", ".jpeg", ".csv", ".json"}
PROTECTED = re.compile(r"\b(?:send|publish|push|merge|delete|pay|share|forward|invite|attach|upload|person|people|contacts?|recipients?)\b")
BACK = re.compile(r" (?:again|once more|back (?:up|on screen)|(?:that |the )?(?:same |last )?(?:one |file )?(?:(?:as |from )?before|"
                  r"(?:we|i|you) (?:was |were |just |last |had )*(?:using|used|working on|looking at|reading|in|on|up|open|opened|closed|had)(?: last| before| a minute ago)?))$")


def reopened(host, s, said, indices):
    """Only a document actually opened from this very list can win a tie. Never the first search hit."""
    if s.asking or s.verb not in ("open", "to") or s.focus not in indices:
        return
    order = re.fullmatch(r"(reopen|bring back|get|pull up|pull|open|show me) (.+)", said)
    if not order or PROTECTED.search(said) or re.search(r"\b(?:and|then|when|tomorrow|later)\b", said):
        return
    goal = getattr(getattr(host, "terppilot", None), "goal", "")
    if goal and PROTECTED.search(clean(goal)):
        return
    topic = BACK.sub("", BACK.sub("", order[2]))
    if topic == order[2] and order[1] not in ("reopen", "bring back"):
        return
    topic = re.sub(r"^(?:the |that |my )| (?:file|doc|document)(?: up)?$", "", topic)
    if not topic or topic in IT or PLACE.search(topic) or program(host, topic, indices, s):
        return
    if os.path.splitext(s.names[s.focus])[1].casefold() not in DOCUMENTS or newer(host, s) or host.addons["system"].newer():
        return
    stems = [clean(os.path.splitext(name)[0]) for name in s.names]
    if topic.endswith(" notes") and not any(f" {topic} " in f" {name} " for name in stems):
        topic = topic[:-6]
    if topic in stems and topic != stems[s.focus]:
        return
    if f" {topic} " in f" {stems[s.focus]} ":
        return make(s, "open", s.focus)


def quick(host, text, window, *, jobs_only=False):
    s = current(host)
    if not s or jobs_only and s.kind != "jobs" or not text or len(text) > 300 or not local(host):
        return
    import course
    import tongue
    import phrasing
    # Only a label may be quoted, never the instruction or an ordinal.
    label = LABEL.search(text)
    if label:
        name = clean(label[1])
        if not name or name in IT or PLACE.search(name) or VERB.match(name + " ") or not any(f" {name} " in f" {clean(n)} " for n in s.names):
            return
        text = text[:label.start()] + label[1] + text[label.end():]
    if tongue.code != "en" or course.tentative(text.replace("?", ".")):
        return
    if getattr(getattr(host, "terppilot", None), "open", False) and not s.asking and s.kind != "play":
        return
    addons = host.addons
    if getattr(addons.get("digits"), "shown", None) or getattr(addons.get("quiz"), "test", None) or getattr(getattr(addons.get("formfill"), "walk", None), "on", False):
        return
    said = clean(text)
    if not said or said in ("yes", "no", "ok", "okay", "sure", "go on", "forget it") or re.match(r"^(?:no|never|wait|maybe|stop|don't|do not|unless|if)\b", said):
        return
    indices = s.asking[1] if s.asking else tuple(range(len(s.names)))
    legacy = None
    if s.kind == "jobs":
        import jobs
        if "jobs" not in addons:
            return
        if not label and not s.asking and not re.search(r"\b(?:last|bottom|end)\b", said):
            legacy = jobs.chosen(text)
            if legacy and legacy[1] > len(indices):
                return
    # "Do that again, but for blue" qualifies a repeat, not a second order.
    said = re.sub(r"\b(same(?: thing)?|do (?:it|that)(?: again)?) (?:but|this time) (?=for |with |on |to )", r"\1 ", said)
    said = re.sub(r" in there(?= (?:please|for me|thanks)$|$)", "", said)
    repeating = s.focus is not None and REPEAT.search(said)
    request = re.search(r"\b(?:can|could|would|will) (?:you|we)\b", said)
    if not legacy and (UNSAFE.search(said) or "?" in text and not (request or repeating)):
        return
    said = phrasing.END.sub("", LEAD.sub("", phrasing.START.sub("", said)))
    if s.kind == "files":
        if step := reopened(host, s, said, indices):
            return step
        if "," in text and re.match(r"(?:open|pull up|bring up) ", said) and PLACE.search(said):
            said = re.sub(r" (?:for me|please|on that list)(?= )", "", said)
    said = TAIL.sub("", said)
    m = VERB.match(said)
    if m:
        verb, target = m.lastgroup, said[m.end():]
    else:
        verb, target = s.asking[0] if s.asking else "", said
        # Spoken topic first: "The blue one, open that". Require a clause
        # boundary and a pronoun; never turn words inside a name into a verb.
        if "," in text:
            topic, _, tail = text.rpartition(",")
            tail = phrasing.END.sub("", phrasing.START.sub("", clean(tail)))
            after = VERB.match(tail)
            if after and tail[after.end():] in IT:
                m, verb, target = after, after.lastgroup, phrasing.START.sub("", clean(topic))
    if label and (not m or f" {name} " not in f" {target} "):
        return
    if legacy:
        matches = resolve(s, target.removesuffix(" first"), indices) if m else None
        if matches is None or legacy[1]-1 in matches:
            return make(s, legacy[0], legacy[1]-1)
        return Question(do="ask", say="Those don't match. Which job do you mean?")
    if verb in ("open", "to") and target.endswith(" up"):
        target = target[:-3]
    if not verb and s.focus is not None and s.verb and (target in IT or repeating or s.kind == "jobs" and PLACE.search(target)):
        verb = "again"
        target = re.sub(r"^(?:for|with|how about|what about|next) ", "", target)
    if verb == "again":
        verb = s.verb
        if verb not in ("open", "to", "select", "go", "play", "read", "copy"):
            return
    if s.kind == "jobs" and verb in ("to", "select") and re.match(r"(?:go (?:back )?to|return to|get back (?:to|into)|go with|pick|choose|take|i'll take) ", said):
        verb = "go"
    if not verb:
        if s.kind == "jobs" or not target or target == "one" or target in IT and (s.focus is not None or len(indices) == 1):
            return
        verb = ACTIONS[s.kind].split()[0]
        if s.kind == "headings" and s.keys[0][0] != "link":
            verb = "to"
    if s.kind == "files" and verb == "select":
        verb = "attach"
    if verb not in ACTIONS[s.kind].split():
        return
    matches = resolve(s, target, indices)
    if matches is None or not (m or s.asking or repeating or target in IT or PLACE.search(target)):
        return
    if verb in ("open", "to") and s.kind != "windows" and not s.asking and program(host, target, matches, s):
        return
    if target in IT and not s.asking and newer(host, s):
        return
    if s.kind == "files":
        if target in IT and getattr(addons["system"], "newer", bool)():
            return
        if verb == "attach" and not ("pickers" in addons and addons["pickers"].ready(window, "file")):
            return
    if s.kind == "page" and not (here(s, window) and still(s, window, matches)):
        drop(host)                          # nobody told him this list, he saw it. On another page, or after new rows came in, his words mean what stands there now
        return
    if not here(s, window):
        return Question(do="ask", say="That window or page changed. Please ask for the list again.")
    if len(matches) == 1:
        return make(s, verb, matches[0])
    if len(matches) == 2:
        a, b = (words.shown(s.names[i])[:55] for i in matches)
        question = f"Which one: {a} or {b}?" if a != b else f"Which {a}: number {matches[0]+1} or number {matches[1]+1}?"
    else:
        question = "Which one? Say its number or name." if matches else "I don't see that one. Which number do you mean?"
    ask = Question(do="ask", say=question)
    ask.indices, ask.token, ask.verb = matches or indices, s.token, verb
    return ask


def program(host, target, matches, s):
    """"Open OBS" is the program, also while a file called "obs settings" is on the list. A name on the list that is just that comes first."""
    has = getattr(getattr(host, "desktop", None), "has", None)
    return bool(has and matches and target not in IT and not any(clean(s.names[i]) == target for i in matches) and not PLACE.search(target) and has(target))


def make(s, verb, i):
    n = i + 1
    if s.kind == "jobs":
        import jobs
        step = jobs.Own(do="jobs", act=verb, id=s.keys[i], aloud=True)
    elif s.kind == "files":
        step = Pick(do="pick", act="file", n=n) if verb == "attach" else Pick(do="sys", act="file", n=n, how=verb if verb in ("copy", "delete") else "open")
    elif s.kind == "tabs":
        import tabkeeper
        return tabkeeper.chosen_tab(s, i)
    elif s.kind == "windows":
        step = Pick(do="windowing", act="close" if verb == "close" else "to", n=n, aloud=True)
    elif s.kind == "rows":
        step = Pick(do="menuing", act="open" if verb == "open" else "select", n=n)
    elif s.kind == "menu":
        step = Pick(do="menuing", act="step" if verb == "to" else "choose", n=n)
    elif s.kind == "headings":
        step = Pick(do="headings", act="pick", n=n, verb="go to" if verb == "to" else verb, aloud=True)
    elif s.kind == "choices":
        step = Pick(do="field", act="choose", name=s.names[i])
    elif s.kind == "play":
        step = Pick(do="playit", key=s.keys[i])
    else:
        step = Pick(do="listed", n=i)
    step.token, step.index, step.verb = s.token, i, verb
    return step
