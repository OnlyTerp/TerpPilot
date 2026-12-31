"""Is each part of his order so? Looked up by code before he hears "done" or "it was already so", whatever the brain says.

    owed(parts, look)   the shared rule: [(part, "proved" | "missing" | "cannot")]. look(part) gives True, False, or None when nobody can see it
    states(pilot)       the same for an order on this PC, with the looks below
    missing(pilot)      what the program knows is not there: the brain hears it once, and does it
    conclude(pilot, r)  the end that he hears

What proves a part goes by its kind: a timer stands in the list with its time, an entry in its list, a file lies there and has the content, a program has a window, a box shows the value, the page has the address.
Of a press nothing is left to look at: there the step that was read back counts, see ledger.py. A look says False only when it can see that the thing is not there. Nothing here asks a brain or changes anything.
"""
import contextlib
import os
import re
import time
from pathlib import Path

import onejob
import privacy
import proof
import reflex
import takeback
import tongue
import when
import words
from pc import Trouble

SAYS = {True: "proved", False: "missing", None: "cannot"}
IF = re.compile(r"(?i)\b(?:if|unless|when|whenever|once|until|every|each|either|or)\b")
TIMER = re.compile(r"(?i)\btimers?\b")
SETS = re.compile(r"(?i)^(?:set|start|make|put|add|create|give me)\b")
ON_LIST = re.compile(r"(?i)^(?:add|put|write) (?P<items>.+) (?:to|on|onto|in) (?:my |the |our )?(?P<list>[\w' -]+?) list\b")
VALUE = re.compile(r"(?i)^(?:put|enter|type|write|fill(?: in)?) (?P<value>.+?) (?:in|into) (?:the |my )?(?P<box>.+?)(?: (?P<sure>box|field))?(?: (?:on|of|in) (?:the|this|that) (?:form|page|window|screen))?$")
SETS_TO = re.compile(r"(?i)^(?:set|change|switch) (?:the |my )?(?P<box>.+?)(?: (?P<sure>box|field))? to (?P<value>.+)$")
OPENS = re.compile(r"(?i)^(?:open|launch|start|bring up|switch to|go to|show(?: me)?) (?:up )?(?:the |my )?(?P<what>[^,;]+)$")
ADDRESS = re.compile(r"(?i)^(?:https?://)?[\w-]+(?:\.[\w-]+)+(?:/\S*)?$")
NO_FILES = re.compile(r"(?i)\.(?:com|org|net|io|dev|de|fr|es|it|uk|edu|gov|app|ai)\b")
PLACES = {"window", "app", "program", "tab", "page", "form", "box", "field", "file", "folder"}
SAVES = re.compile(r"(?i)^(?:save|store)\b(?!.*\b(?:as|called|named|under)\b)")
# What can be seen to have been done or not. "Use that", "keep it short" and "for the meeting" say how or why, and are no part that could be missing
ACTS = {"press", "send", "run", "open", "start", "play", "close", "get", "out", "delete", "move", "copy", "rename", "save"}
MORE_ACTS = set("test commit push merge install print call undo".split())
DOUBTS = re.compile(r"(?i)\b(?:(?:could|can|did|do|does|was|were|is|are|has|have|had|will|would)(?:n['\u2019]?t| not)|cannot|never|unable to|not (?:sure|certain|checked|tested|verified|confirmed|saved|sent|done|finished|able)|unsure|uncertain|untested|unverified|nothing (?:was|is|went)|failed|missing|please (?:check|look|open))\b")
# Of those, what it says it could not look at or finish. "rates.ods was not changed" is no doubt
UNSURE = re.compile(r"(?i)\b(?:(?:could|can|did|do|have|has|was|were)(?:n['\u2019]?t| not)(?: \w+){0,2} |cannot (?:\w+ )?|unable to |not (?:yet |been |fully )?)(?:verif|check|confirm|test|see\b|tell\b|finish|complet|find\b|open\b|get\b|sure\b|certain\b|save)\w*|\b(?:unsure|untested|unverified)\b|\bplease (?:check|have a look|look|open)\b")
# A press or a file whose end nobody has seen: what else was written does not prove that
LOOSE = re.compile(r"(?i)\bI (?:pressed|chose|clicked|sent|filled|only)\b|\bon the disk\b|\bwas not saved\b|\bnot saved\b|\bnothing shows\b|\bstill open\b")
AS_TOLD = re.compile(r"(?i)\bas (?:you|he) (?:asked|said|wanted|told)|\b(?:you|he) (?:asked|told|said|wanted)\b")
CLAIMED = re.compile(r"(?i)\b(?:done|set|made|saved|added|created|wrote|written|copied|moved|sent|finished|completed?|ready|updated|changed|filled|pressed|deleted|removed|renamed|opened|closed|started|play(?:s|ing|ed)|submitted|posted|replied|forwarded|installed|downloaded|uploaded|printed|cleared|emptied|archived|went out|gone|(?:is|are) (?:there|in|on|now|open))\b")
BARE = re.compile(r"(?i)^\W*(?:(?:and|so|okay|great|yes)\W+)*(?:(?:it|that|this|everything|all(?: of it| parts)?|both|the (?:job|rest))(?:['\u2019]s| is| are| was| were)? )?(?:now |all |already )?(?:done|finished|complete[d]?|ready|set|good to go)(?: (?:as (?:you )?asked|now|for you|both))?\W*$")
# Why he asks, and a word to begin with: nothing that could be done. "I need a timer" is an order, so only these
POLITE = re.compile(r"(?i)\b(?:anything else|what (?:next|now|else)|something else|need more|all right|okay)\b")          # no question that waits for his word
REASON = re.compile(r"(?i)^(?:go ahead|i(?:['\u2019]?m| am) \w+ing\b.*|(?:i )?need (?:it|this|that|them) (?:for|by|in|at|on|before)\b.*|(?:it['\u2019]?s|it is|this is|that['\u2019]?s) (?:for|because)\b.*)$")
ASKS = re.compile(r"(?i)^(?:what|when|where|who|whose|which|why|how|is|are|was|were|do|does|did|has|have|tell me|say)\b")
TO_SEE = re.compile(r"(?i)^i (?:need|want|have|would like) to (?:see|look at|check|know)\b")
READS = {"find", "read", "list", "status", "search", "show", "more", "waiting", "where", "check", "folder"}
BOXES = {"Edit", "ComboBox", "Spinner"}


def owed(parts, look):
    out = []
    for part in parts:
        try:
            so = look(part)
        except (OSError, Trouble, ValueError, KeyError, AttributeError, TypeError, LookupError):
            so = None                           # it could not be looked at, and that proves nothing
        out.append((part, SAYS[so]))
    return out


class Look:
    """One look at the end of a job."""

    def __init__(self, pilot):
        self.pilot, self.host = pilot, pilot.host
        self.addons = getattr(pilot.host, "addons", None) or {}
        self.wall = getattr(pilot, "job_wall", 0) or time.time() - (time.perf_counter() - pilot.began)

    def __call__(self, part):
        part = tongue.en(part) if tongue.code != "en" else part
        if IF.search(part) or tongue.QUOTATION.search(part):
            return None
        for look in (self.timer, self.entry, self.file, self.saved, self.value, self.place):
            if (so := look(part)) is not NotImplemented:
                return so
        return None

    def timer(self, part):
        if not TIMER.search(part) or not SETS.match(part):
            return NotImplemented
        timers = getattr(getattr(self.host, "s", None), "timers", None) or getattr(self.addons.get("habits"), "timers", None)
        if timers is None:
            return None
        rows, wanted, now = [*timers.all, *getattr(timers, "ringing", ())], when.length(part), time.time()
        if not wanted:
            return None if rows else False
        seconds = wanted[0]
        for t in rows:
            left = t["left"] if "left" in t else t["at"] - now
            if abs((t.get("long") or 0) - seconds) <= 1 and left >= seconds - (now - self.wall) - 60 or abs(left + (now - self.wall) / 2 - seconds) <= (now - self.wall) / 2 + 2:
                return True
        ran = any(s.get("do") == "timer" and not s.get("cancel") for s in self.pilot.steps)
        return None if ran and seconds <= now - self.wall + 2 else False         # it has rung by now

    def entry(self, part):
        m, lists = ON_LIST.match(part), self.addons.get("lists")
        if not m:
            return NotImplemented
        if not lists:
            return None
        name = lists.called(m["list"])
        if not lists.path(name).exists():       # a list of another program, for all that is known here
            return None if any(s.get("do") not in ("look", "list") for s in self.pilot.steps) or hasattr(self.pilot.window, "tap") else False
        have = [set(map(takeback.stem, words.clean(x))) for x in lists.items(name)]
        wanted = [set(map(takeback.stem, words.clean(x))) - {"a", "an", "some", "the"} for x in re.split(r",\s*(?:and )?|\s+and\s+", m["items"])]
        there = [any(w <= x for x in have) for w in wanted if w]
        return True if there and all(there) else False if any(s.get("do") == "list" for s in self.pilot.steps) or not any(there) else None

    def file(self, part):
        import fileproof
        names = [m[0] for m in onejob.FILE.finditer(part) if not NO_FILES.search(m[0])]
        if not names:
            return NotImplemented
        files, order = getattr(self.addons.get("system"), "files", None), fileproof.request(part)
        if order and order.how in ("copy", "move") and order.to and (name := order.filename()) and files:
            there = Path(fileproof.destination(files, order.to)) / name
            if not there.is_file():
                return False
            others = [p for p in self.spot(name)[0] if p != there]
            if order.how == "copy":
                return True if not others or any(same(p, there) for p in others) else False
            return None if any(same(p, there) for p in others) else True
        wanted = {x.partition(" ")[2]: x.partition(" ")[0] for x in onejob.named_files(part)}
        for name in names:
            if wanted.get(name) != "write":
                return None
            there, whole = self.spot(name)
            if not there:
                return False if whole else None
            if not any(p.stat().st_mtime >= self.wall - 1 for p in there):
                return None                     # it was there before. Whether it says what he wants, nobody has compared
        return True

    def saved(self, part):
        """"And save it", without a name: the file on the disk and the window that it is open in say it."""
        if not SAVES.match(part):
            return NotImplemented
        import files_kept
        me = self.pilot
        if [p for p in files_kept.unsaved(me) if p not in getattr(me, "kept_off", ())]:
            return False
        if any(s.state == "yes" for s in me.saves.values()) or getattr(me, "fetched", None) and any(me.fetched.values()):
            return True
        if any(s.get("do") in ("write", "file") and s.get("act") not in ("read", "list", "find", "run") for s in me.steps) and not any(s.get("do") in ("cells", "doc", "set", "type") for s in me.steps):
            return True                         # a file step has put it on the disk itself
        import door
        got = door.ask(self.host, "office", "filed", me.window, wait=2, other=None, broke=None) if me.window is not None else None
        if type(got) is tuple and len(got) == 2 and got[0]:
            return False if got[1] else os.path.getmtime(got[0]) >= self.wall - 2 or None
        return None

    def spot(self, name):
        if work := self.addons.get("filework"):
            there, whole = work.spot({name.casefold()})
            return there.get(name.casefold(), []), whole
        return [], False

    def value(self, part):
        m = VALUE.match(part) or SETS_TO.match(part)
        window = self.pilot.window
        if not m or window is None:
            return NotImplemented
        box, value = proof.flat(m["box"]), m["value"].strip(" '\"")
        rows = [r for r in (getattr(window, "rows", None) or {}).values() if r.get("role") in BOXES and proof.flat(r.get("label")).rstrip(" :*") == box]
        if len(rows) != 1 or rows[0].get("is_password"):
            return None if m["sure"] or rows else NotImplemented
        if proof.same_value(value, rows[0].get("value")):
            return True
        job = getattr(getattr(self.pilot, "ledger", None), "job", None)
        if job and not any(e.get("go") for e in job.did):       # what was sent or saved leaves an empty box behind
            return None if any(proof.flat(e.get("box")).rstrip(" :*") == box for e in job.did) or any(s.get("do") in ("type", "key") for s in self.pilot.steps) else False
        return None if any(s.get("do") in ("set", "type", "click", "key", "menu", "point") for s in self.pilot.steps) else False

    def place(self, part):
        m = OPENS.match(part)
        if not m:
            return NotImplemented
        what, window = m["what"].strip(" .!"), self.pilot.window
        if ADDRESS.match(what):
            return True if proof.leads_to(what, getattr(window, "url", "") or "") else None
        name = {takeback.stem(w) for w in words.clean(what)}
        desk = getattr(self.pilot, "asks_desktop", None) or getattr(getattr(self.host, "s", None), "desktop", None)
        for w in desk.windows() if name and desk else ():
            if name <= {takeback.stem(x) for x in words.clean(re.sub(r"[._]", " ", f"{w.get('app_name') or ''} {w.get('title') or ''}"))}:
                return True
        return None


def same(a, b):
    with contextlib.suppress(OSError):
        if os.path.getsize(a) == os.path.getsize(b):
            with open(a, "rb") as f, open(b, "rb") as g:
                while (x := f.read(1 << 20)) == g.read(1 << 20):
                    if not x:
                        return True
    return False


def parts(pilot):
    """The parts that he still wants."""
    bars = getattr(pilot, "bars", None)
    some = bars.parts(pilot.goal) if bars else takeback.split(pilot.goal)
    return [x for x in some if not (onejob.STAYS.match(x) or takeback.read(x) or bars and (x in bars.held or bars.off(x)))]


def changed(pilot):
    """Did he change something of it afterwards? Then his first words prove nothing any more."""
    goal, plan = str(pilot.goal or ""), getattr(getattr(pilot, "ledger", None), "plan", None)
    first = getattr(getattr(pilot, "bars", None), "goal", "")
    if first and goal.startswith(first) and (more := goal[len(first):].strip()):
        back = takeback.read(more)
        if not back or not back.only:
            return True
        goal, plan = first, None                # "without the milk": the other parts are as he said them first
    return bool(plan and plan.changed or words.corrects(goal) or re.search(r"(?i)[,.;]\s*(?:no|wait|actually|sorry|make that|i mean)\b", goal))


def states(pilot):
    if pilot.guest or not pilot.host or not isinstance(pilot.goal, str) or changed(pilot):
        return []
    return owed(parts(pilot), Look(pilot))


def so(pilot, part):
    return not pilot.guest and bool(pilot.host) and owed([part], Look(pilot))[0][1] == "proved"


def missing(pilot):
    return [x for x, so in states(pilot) if so == "missing"]


def belongs(want, part):
    """Is this entry of the job's list, "write a.txt" or "set a timer for 20 minutes", about that part?"""
    a, b = proof.flat(want), proof.flat(part)
    return a in b or b in a or a.startswith("write ") and a.partition(" ")[2] in b


def does(step, deed=""):
    """What this step did, in the same words as takeback.groups: only what it is called by, never what was written or looked for with it."""
    do, act = str(step.get("do") or ""), str(step.get("act") or "").casefold()
    if do in ("look", "scroll", "answer", "wait", "peek") or act in READS or do == "sys" and act == "file" and str(step.get("how") or "") in ("", "open"):
        return {"open"} if act == "file" else set()
    out = {takeback.VERB[w] for w in takeback.tokens(f"{act} {step.get('how') or ''}") if w in takeback.VERB}
    out |= dict(set={"write"}, type={"write"}, write={"write", "make"}, cells={"write"}, doc={"write"}, timer={"write", "start"}, click={"press"}, point={"press"}, key={"press"}, menu={"press"},
                play={"play"}, playit={"play"}, window={"open"}, tab={"open"}, go={"open"}, open={"open"}).get(do, set())
    if step.get("send") is True:
        out.add("send")
    if do in ("click", "point", "menu", "key"):
        out |= {takeback.VERB[w] for w in takeback.tokens(deed) if w in takeback.VERB}         # what stands on the button is what it does
    return out or {"something else"}


def before(pilot, part):
    """Was that pressed before a program asked something? His answer goes on with the same order, and the steps of the first half are no longer in the list."""
    if "press" not in takeback.groups(part):
        return False
    names = {takeback.stem(w) for w in takeback.tokens(part) if w not in takeback.SMALL and w not in PLACES and takeback.VERB.get(w) != "press"} - {"button"}
    return bool(names) and any(names <= {takeback.stem(w) for w in takeback.tokens(d)} for d in getattr(pilot, "pressed_before", ()))


def stepped(pilot, part):
    """Did a step of this job do this to that thing? The same deed and the same object, in one step: a mail that was looked for or only written was not sent, and a report that was opened is not deleted."""
    wants, press = takeback.groups(part), "press" in takeback.groups(part)
    names = {takeback.stem(w) for w in takeback.tokens(part) if w not in takeback.SMALL and w not in PLACES and (w not in takeback.VERB or press and takeback.VERB[w] != "press")}
    deeds = [str(x) for x in getattr(pilot, "deeds", ()) if x]
    if "send" in wants and not press and getattr(pilot, "delivery", None):
        return True
    if before(pilot, part):
        return True
    for step in pilot.steps:
        if step.get("do") in ("click", "point", "menu", "key") and deeds:
            mine = next((d for d in deeds if (names & {takeback.stem(w) for w in takeback.tokens(d)} if names else wants & {takeback.VERB.get(w) for w in takeback.tokens(d)})), "")
        else:
            mine = ""
        did = does(step, mine)
        if not did or wants and not any(a == b or frozenset((a, b)) in takeback.ALIKE for a in wants for b in did):
            continue
        said = {takeback.stem(w) for w in takeback.tokens(" ".join(re.findall(r"\w+", str([v for k, v in step.items() if k not in ("ms", "do", "act")]))) + " " + mine)}
        if names & said or not names and (wants & did & {"send", "save", "get", "play"} or "play" in did and "start" in wants):
            return True
    return False


def lies(part):
    """A copy or a move: that the file lies there is all there is to it. Of one that was written the job's own list knows more, as whether somebody has changed it since."""
    import fileproof
    order = fileproof.request(part)
    return bool(order and order.how in ("copy", "move"))


def acts(part):
    said = takeback.tokens(part)
    return bool(onejob.field(part)[0] or takeback.groups(part) & ACTS or said and said[0] in MORE_ACTS)


def ran(pilot, part):
    """"Run the tests": a command that went through shows it."""
    job = getattr(getattr(pilot, "ledger", None), "job", None)
    said = takeback.tokens(part)
    return bool(said and (said[0] in MORE_ACTS or "run" in takeback.groups(part)) and job and any(e["ok"] and e["what"].startswith("ran ") for e in job.did))


def changed_something(pilot):
    job = getattr(getattr(pilot, "ledger", None), "job", None)
    return any(e["ok"] and e["do"] not in ("look", "find", "sys", "window", "open", "go", "tab") and not e["what"].startswith("looked into ") for e in job.did) if job else bool(pilot.steps)


def conclude(pilot, done, left=None):
    """(parts that are so, parts that are not so, parts that nobody could check). left: what the job's own list has no step for; then only those can be the third, without what a look has proven.
    Nothing is called done that neither a look nor a step has shown."""
    some, bars = states(pilot), getattr(pilot, "bars", None)
    proved, gone = [x for x, so in some if so == "proved"], [x for x, so in some if so == "missing"]
    if left is not None:
        worked, out = changed_something(pilot), []
        for x in [*left, *(x for x, so in some if so == "cannot" and OPENS.match(x) and not stepped(pilot, x) and x not in left)]:      # "switch to the Notes window": a step to some window is none to that
            if any(belongs(x, p) and not (x.startswith("write ") and p in proved and not lies(p)) for p in proved + gone) or bars and bars.off(x):        # what he took back is not missing
                continue
            if before(pilot, x):
                continue
            if x.startswith("write "):
                name = x.partition(" ")[2]
                there, whole = Look(pilot).spot(name)
                if not there and whole:
                    gone.append(x)
                    continue
            if not x.startswith(("write ", "put ")) and worked and (not acts(x) or ran(pilot, x)):
                continue                        # it says how the work is to be, and the work was done and read back
            if not x.startswith("write ") and SAVES.match(x) and (so := owed([x], Look(pilot))[0][1]) != "cannot":
                if so == "missing" and x not in gone:
                    gone.append(x)
                continue
            out.append(x)
        return proved, gone, out
    opens = any(OPENS.match(x) for x, _ in some)
    some = [(x, so) for x, so in some if so != "cannot" or not (REASON.match(x) or opens and TO_SEE.match(x))]       # "I need to see Wednesday, open the calendar": the second is how he gets to see it
    dim = [x for x, so in some if so == "cannot" and not stepped(pilot, x)]
    return [x for x, _ in some if x not in gone + dim], gone, dim


def shown(pilot, done):
    """Each part of the order was looked up and is so. Then "I couldn't confirm the result" of a single step is no news any more."""
    if not done or done.get("status") not in ("unproven", "unverified") or not done.get("calls") or done.get("report") or getattr(pilot, "delivery", None):
        return
    some = states(pilot)
    if len(some) > 1 and all(so == "proved" for _, so in some):
        done.update(status="done", say=sentence([x for x, _ in some], (), ()), proof=["read back"])


def told(pilot, done):
    """An order without a list of its own, see ledger.conclusion for the others: he hears which part is not so, or could not be checked."""
    if not done or done.get("status") not in ("done", "answer") or not done.get("calls") or getattr(getattr(pilot, "ledger", None), "plan", None):
        return
    good, gone, dim = conclude(pilot, done)
    says = re.split(r"(?<=[.!?])\s+(?=\S)", str(done.get("say") or "").strip())
    asks = [q for x in says if x.endswith("?") and (q := question(x)) and not POLITE.search(q)]
    if done["status"] == "answer" and asks == says:
        return                                  # nothing but a question to him
    if done["status"] == "answer":
        dim = [x for x in dim if acts(x) and not ASKS.match(x)]         # an answer to something else he asked claims nothing
    if gone or dim and len(good + dim) > 1:     # as many steps as parts prove nothing: the second can be another deed, or for somebody else
        done.update(status="unproven", say=" ".join(filter(None, (honest(done.get("say"), gone + dim, True), sentence(good, gone, dim), *asks))))
        done.pop("proof", None)


def thing(part):
    """(what, how it is when it is so, how when not) in plain words: he hears "Rome is not in the City box", and never a piece of his order."""
    part = part.strip(" .,;!")
    verb, _, rest = part.partition(" ")
    rest = re.sub(r"(?i)^(?:up|out|down|off|on|new|me)\s+", "", rest)
    names = onejob.FILE.findall(part)
    said, kind = takeback.tokens(part), takeback.groups(part)
    short = re.sub(r"(?i)(?:\s+(?:the|a|an|my|your|of|for|to|in|on|at|each|every|and))+$", "", " ".join(re.split(r"(?i)[,;:]|\s+(?:so (?:that )?|which|that|because|with|using|from|in the order|and)\b", rest)[0].split()[:7]))
    if TIMER.search(part) and SETS.match(part):
        at = when.length(part)
        return (f"a timer for {clock(at[0])}" if at else "the timer"), "is set", "is not set"
    if m := ON_LIST.match(part):
        return m["items"], f"stands on the {m['list']} list", f"does not stand on the {m['list']} list"
    if (m := VALUE.match(part) or SETS_TO.match(part)) and not names:
        return m["value"].strip(" '\""), f"stands in the {m['box']} box", f"does not stand in the {m['box']} box"
    if names and part.startswith("put ") and part.endswith("back as it was"):
        return names[0], "is as it was before", "is not as it was before"
    if names and "delete" in kind:
        return names[0], "is gone", "is still there"
    if names:
        import fileproof
        order = fileproof.request(part)
        to = re.sub(r"(?i)^(?:my|the) ", "", order.to) if order else ""
        where = "on your desktop" if to.casefold() == "desktop" else f"in your {to.lower()}" if re.fullmatch(fileproof.USUAL, to, re.I) else f"in {to}" if to else "there"
        if order and order.how in ("copy", "move") and order.to:
            return order.filename() or names[0], f"is {where}", f"is not {where} yet"
        return names[-1], "is as you want it", "is not there yet"
    if SAVES.match(part):
        return "it", "is saved", "is not saved yet"
    if "press" in kind:
        return re.sub(r"(?i)^(?:on )?(?:the )?|\s+(?:button|key)?\s*(?:on|in|at) (?:the|this|that)\b.*$", "", rest).strip() or "that button", "was pressed", "was not pressed"
    if "send" in kind:
        return ("the mail" if re.search(r"(?i)mail", part) else "the message" if re.search(r"(?i)message|text", part) else "it"), "went out", "did not go out"
    if "play" in kind:
        return short or "it", "plays", "does not play"
    if "delete" in kind:
        return short or "it", f"{be(short)} gone", f"{be(short)} still there"
    if m := OPENS.match(part):
        return re.sub(r"^(?=[A-Z][\w ]* (?:window|tab|page)$)", "the ", m["what"]), "is open in front", "is not open"
    if "run" in kind:
        short = re.sub(r"(?i)\s*\brunning\b.*", "", short)
        return (short, "ran", "did not run") if short and short.casefold() not in takeback.POINTS else ("it", "runs", "does not run")
    if said and said[0] in MORE_ACTS:
        past = dict(test="tested", commit="committed", push="pushed", merge="merged", install="installed", print="printed", undo="undone").get(said[0])
        return short or "it", f"{be(short)} {past or 'done'}", f"{be(short)} not {past or 'done'}"
    return short or "it", f"{be(short)} as you want it", f"{be(short)} not as you want it"


def be(what):
    return "are" if re.search(r"(?i)[a-z]{2}[^s\W]s$", what) else "is"


def clock(seconds):
    out = [f"{n} {name}{'s' * (n != 1)}" for n, name in ((int(seconds // 3600), "hour"), (int(seconds % 3600 // 60), "minute"), (int(seconds % 60), "second")) if n]
    return " and ".join(out)


def unsaid(gone, dim):
    """What is not so, and what nobody could check, each part by itself."""
    if tongue.code != "en":
        return tongue.say(f"Not done: {'; '.join(privacy.scrub(x)[:120] for x in [*gone, *dim])}.") if gone or dim else ""
    cap = lambda x: x if onejob.FILE.match(x) else x[:1].upper() + x[1:]
    out = [cap(f"{privacy.scrub(what)[:90]} {no}.") for what, _, no in map(thing, gone) if no != "is not there yet"]
    if lack := [privacy.scrub(what)[:90] for what, _, no in map(thing, gone) if no == "is not there yet"]:
        out.append(f"There is no {' and no '.join(dict.fromkeys(lack))} yet.")
    if dim:
        by = {}
        for what, yes, _ in map(thing, dim):
            by.setdefault(yes, []).append(privacy.scrub(what)[:90])
        said = [f"{listed(dict.fromkeys(xs))} {re.sub('^(?:is|stands|was)', lambda m: dict(is_='are', stands_='stand', was_='were')[m[0] + '_'], yes) if len(set(xs)) > 1 else yes}" for yes, xs in by.items()]
        out.append(f"I could not check whether {listed(said)}.".replace("are as you want it", "are as you want them"))
    return " ".join(out)


def listed(xs):
    xs = list(xs)
    return ", ".join(xs[:-1]) + " and " + xs[-1] if len(xs) > 1 else xs[0]


def question(x):
    """"Sent it to Ben, should I archive it?": what he is asked, without what is claimed before it or with it."""
    for m in re.finditer(r"(?i)(?:^|[,;:]\s*(?:(?:but|and|so|or)\s+)?|\s+[-\u2013\u2014]+\s*|\u2014|\s+(?:but|and|so)\s+)(?=(?:should|shall|may|can|could|would|will|do|does|did|is|are|was|were|have|has|which|what|who|whom|whose|where|when|how|why|want)\b)", x):
        if m.start() and not CLAIMED.search(x[:m.start()]):
            break                               # "For Ben, which address?"
        x = x[m.end():]
        break
    else:
        if CLAIMED.search(x):
            return ""                           # "I sent it, right?"
    if m := re.search(r"(?i),?\s+(?:now that|since|because|after|as) (?=.*)", x):
        x = x[:m.start()] + "?" if CLAIMED.search(x[m.end():]) else x
    return x[:1].upper() + x[1:]


def doubted(x):
    """"I sent it but did not check the inbox": of that only what it did not do."""
    parts = re.split(r"(?i)(?:,\s*|\s+)(?:but|and|though|although|however)\s+|;\s+", x)
    keep = [p for p in parts if DOUBTS.search(p)]
    if not keep or not any(p not in keep and (CLAIMED.search(p) or any(w in takeback.VERB for w in takeback.tokens(p))) for p in parts):
        return x
    keep = " and ".join(keep).strip()
    keep = re.sub(r"(?i)^(?=(?:could|can|did|do|was|have|am)(?:n['\u2019]?t| not)\b|cannot\b|never\b)", "I ", keep)
    return keep[0].upper() + keep[1:].rstrip(".! ") + "."


def honest(say, open_=(), only_doubts=False):
    """What of the brain's last words he shall hear: what it says it did not do or check, always. A claim about a part that is open, and a bare "all done", never. only_doubts: nothing but that."""
    names, out = set(), []
    for x in open_:
        names |= {takeback.stem(w) for w in takeback.tokens(x) if w not in takeback.SMALL and w not in takeback.VERB and w not in PLACES}
    for x in re.split(r"(?<=[.!?])\s+(?=\S)", str(say or "").strip()):
        if only_doubts:
            if x.endswith("?"):
                continue                        # told() knows about those
            x = doubted(x)
        told = names & {takeback.stem(w) for w in takeback.tokens(x)} and CLAIMED.search(x)
        if (UNSURE if only_doubts and not open_ else DOUBTS).search(x) and not (only_doubts and AS_TOLD.search(x)) or not (only_doubts or BARE.match(x) or told):
            out.append(x)
    return " ".join(out).strip()


def sentence(good, gone, dim):
    """The end of an order without a list of its own."""
    done = f"Done: {'; '.join(privacy.scrub(x)[:120] for x in good)}." if good and (gone or dim) else "Done." if good else ""
    return " ".join(filter(None, (done, unsaid(gone, dim))))
