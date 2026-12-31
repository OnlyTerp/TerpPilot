"""One list of what is going on and what stopped: "what was I doing?".

Nothing is kept here. Every row is read out of the part that has the thing: a routine or a long request (course.py, runs.py), a background agent (workers.py), a message that waits for its
chat or for an answer (agents.py), a watch or a plan (habits.py), and what is late or stands in line (late.py). Go on and Forget are done by that part as well.

    rows()      all of it: what stopped first, then what waits, what runs, and what is done
    press       go on with one row, stop or forget it: the store that has it does that
    add         one more store. A row is a dict(id, state, text, why, at, when, can) and more is not needed

Listing starts nothing. After a crash each of them stands still until he says or clicks "go on". Only his own words or his click do that: a model can ask for the list and for nothing else.
"""
import re
import threading
import time

import course
import door
import pointing
import privacy
import reflex
import tongue
import words
from outcome import Outcome
from pc import Declined, Trouble
from when import clock

STATES = "cut", "failed", "stopped", "paused", "yours", "queued", "working", "done"         # in this order
TOLD, LISTED = 5, 30            # rows that are said aloud, and shown
ASKS = re.compile(r"(?:what (?:was i|were we|have i been|was i just) (?:doing|in the middle of|up to)(?: (?:just now|before|earlier|here|last|again))*|what did (?:i|we) have (?:going|running|open)(?: on)?|"
                  r"(?:show|list|tell|give) (?:me )?(?:all )?(?:of )?(?:my|the|your) (?:open |running |current )?(?:jobs|tasks in progress)|what (?:jobs|tasks) (?:are there|do i have(?: open| running)?|are (?:still )?(?:open|running))|"
                  r"(?:where|how) (?:do|are) (?:all )?(?:my|the) (?:jobs|open tasks) (?:stand|doing))")
# People put it in many ways, but all of them use the same few words. A sentence counts when it has no other word: "what was I doing in the spreadsheet" is about the spreadsheet.
FILL = set("""aren't asked batch both bunch check complete current did each every give handle i'm progress quick run set situation stands state survive through told whole while a about actually after again all alright alright am an and any anything are assistant at back be been before but by can check completely could currently did didn't do does everything exactly for from get give going got had hang hanging has have haven't
hello hey hi hmm how i i'd i'm i've in is it it's just kind kinda know last left like list little lost me mind moment my now of off ok okay on one ones only or our over overview please question quick quickly read real really remember remind rundown see should show
half-done open since so some sort status still stuff summary sure tell terp terppilot thanks that that's the them then there these gone finish alive they thing things this those time to today track uh um up us wait want was we well were what what's whatever when where where's which while who with would yeah yes
yo you you've your yet earlier around away here out sitting else forgot forget lying update might it'd what've what're there's right hold""".split())
JOBS, WORK = {"job", "jobs"}, {"task", "tasks", "stuff", "things", "everything", "anything", "thing", "work", "requests"}
STATE = set("running paused waiting queued queue interrupted killed stopped unfinished half halfway done finished finish pending active hold background cut died dead incomplete progress started start stuck stand".split())
EVENT = set("crash crashed crashing froze freeze restart restarted reboot rebooted died quit closed close shut dropped drop power cut outage break lunch left stepped went stopped sleep asleep opened interruption logged".split())
THINGS = set("pc computer laptop machine windows app program internet connection system screen desk".split())
DOING = re.compile(r"\b(?:was i|were we|i was|we were|have i been)\b(?: \w+)? (?:doing|up to|working on|in the middle of|busy with)\b|\bmiddle of\b")
ASKING = re.compile(r"\b(?:what|what's|which|where|show|list|give|tell|remind|status|overview|rundown|summary|how|any|anything)\b")
NOUN = r"(?:one|ones|job|jobs|task|tasks|item|items|entry|option|thing|request)"
# One of the rows that were just read out: the words that may stand around its number
ROW = re.compile(rf"\b(?:the )?(?P<nth>{'|'.join(course.ORDINALS)}|[0-9]+(?:st|nd|rd|th))(?: {NOUN})?\b|\b(?:{NOUN} number|number|{NOUN}) (?P<n>[a-z]+|[0-9]+)\b")
DROPS = re.compile(r"\b(?:forget(?: about)?|drop|dump|scratch|remove|cancel|skip|ditch|delete|lose|kill|dismiss|get rid of|take off|take out|cross out|cross off|throw out|ignore|strike(?: out| off)?|erase|clear out|nix|axe|eliminate|leave out)\b|\b(?:take|pull|cross|knock|strike)\b(?=.* (?:off|out)\b)")
GOES = re.compile(r"\b(?:go|do|start|continue|resume|pick up|tackle|begin|run|launch|finish|pick|choose|(?:i'll|i will|i'd) (?:take|go)|get going|carry on|keep going|let's|proceed)\b")
ROUND = set("""nah oh mm hm a actually ahead alright and back begin can carry continue could do eh finish for from get go going hey hmm i i'd i'll i'm it item just keep left let let's like list me my no now of off ok okay on one out pick please proceed read resume right run launch choose will pull tackle knock strike cross idea
said so start sure take tackle task thanks that that's the then there thing think this to uh um up wait want we well went where with would yeah yep yes you your mentioned told okay started cool again terp terppilot actually maybe job request guess rather list unfinished entry option by these those read please hold
what whatever just""".split())
BESIDE = re.compile(rf"(?:(?:okay|ok|so|um|uh|sure|right|yeah|hmm|well|oh|ah|and) )*(?:(?:the|that) {NOUN}\b.*)?")        # "the one about the server logs, the sixth one, continue that"
MORE_ORDERS = re.compile(r"\b(?:then|but|instead|wait|not (?:that|this)(?: one)?$|no$|and (?:also |then )?(?:open|do|start|send|write|go|forget|drop|cancel|delete|close|call|tell|make|put|show))\b")
SAID = dict(cut="cut off", failed="did not work", stopped="stopped", paused="paused", yours="waits for you", queued="waiting", working="running", done="done")


class Own(pointing.Pick):
    """A step that was made of his own words. What a model writes is a plain dict."""


def number(word):
    return course.ORDINALS.get(word) or course.number(word)


def ago(at, now=None):
    m = int(max((time.time() if now is None else now) - at, 0) // 60)
    return "just now" if m < 1 else f"{m} minute{'s' * (m > 1)} ago" if m < 60 else f"{m // 60} hour{'s' * (m >= 120)} ago"


def hidden(run):
    """Does he keep the window of this run private by now, or did it happen in one?"""
    where = run.get("where") if isinstance(run.get("where"), dict) else {}
    return bool(run.get("private")) or privacy.names.all() is privacy.Names.UNREAD or bool(where) and bool(
        privacy.names.hides(str(where.get("app") or ""), str(where.get("title") or ""), f"https://{where['site']}/" if where.get("site") else ""))


def run_name(run, private):
    if private:
        return "A private request"
    return run.get("goal") or (course.title(run) if run["name"] else "; ".join(run["steps"]))


def overall(said):
    """Does this ask for all of it, in words of his own?"""
    some = set(said.split())
    if not ASKING.search(said) or some - FILL - JOBS - WORK - STATE - EVENT - THINGS - {"doing", "working", "middle", "busy"} or re.search(r"\b(?:don't|do not|never)\b", said):
        return False
    if DOING.search(said):
        return bool(some & EVENT) or bool(re.search(r"\b(?:middle|again)\b", said))
    if some & JOBS:
        return bool(some & (STATE | {"all", "every", "each"}))
    if some & {"everything", "stuff", "things", "tasks"} and some & (EVENT | {"gone", "asked", "told", "earlier"}) and some & (STATE | {"finish", "survive", "going", "status", "handle"}):
        return True
    his = re.search(r"\b(?:did i|do i|have i|had i|i have|i had|i've|i left|did we|i started|my)\b", said)
    return bool(his and some & (WORK | {"what", "what's"}) and some & (STATE - {"running", "start", "started", "done", "finished", "background"} | EVENT - {"left", "opened", "close", "closed", "drop"}) and (some & STATE))


OTHERS = re.compile(r"\b(?:pull|merge|feature|change|access|support|service|friend|follow|connection|review|join|payment|leave|time off|song) requests?\b|\bassigned to\b|\b(?:on|in) (?:this|that|the) (?:page|site|board|project|column|sprint|repo|repository|calendar|sheet)\b")


def theirs(text, window):
    """Is that about jobs, tasks or requests of the page or the program in front, and not about what he gave us to do?"""
    said = " ".join(words.clean(text))
    if OTHERS.search(said):
        return True
    noun = re.search(r"\b(job|task|request)s?\b", said)
    if not noun or window is None or re.search(r"\b(?:you|your|you're|you've|terp|terppilot)\b", said):
        return False
    shown = (str(x or "") for x in (getattr(window, "title", ""), getattr(window, "url", ""), *(r.get("label") for r in getattr(window, "body", None) or (getattr(window, "rows", None) or {}).values())))
    return any(noun[1] in x.casefold() for x in shown)


def chosen(text):
    """("go" or "forget", which row) for words like "forget the second one, I did that yesterday". None if anything in them can mean more."""
    text = re.sub(r"(?i)(?<=\w) first(?=\W*$)", "", text) if len(ROW.findall(text.lower())) > 1 else text        # "let's do the fifth one first"
    parts = [" ".join(words.clean(x)) for x in re.split(r"[,.;!]|\s[-\u2013\u2014]\s", text) if words.clean(x)]
    rows = {n for x in parts for m in ROW.finditer(x) if (n := number(re.sub(r"(?<=\d)(?:st|nd|rd|th)$", "", m["nth"] or m["n"])))}
    if len(rows) != 1 or text.rstrip().endswith("?") and not re.search(r"(?i)(?:^|[,.;!])\W*(?:(?:um|uh|hey|okay|ok|yeah|so)\W+)*(?:can|could|would) you\b[^,.;!]*(?:, please\W*)?$", text) and not re.match(r"(?i)\W*(?:(?:um|uh|hey|okay|ok|yeah|so)\W+)*(?:can|could|would) you\b", text):
        return None
    main = next(i for i, x in enumerate(parts) if any(number(re.sub(r"(?<=\d)(?:st|nd|rd|th)$", "", m["nth"] or m["n"])) for m in ROW.finditer(x)))
    lead = [x for x in parts[:main] if not (BESIDE.fullmatch(x) and not DROPS.search(x) and not GOES.search(x) and not MORE_ORDERS.search(x) and not re.search(r"\b(?:don't|not|never)\b", x))]
    head, tail = " ".join(lead + [parts[main]]), " ".join(parts[main + 1:])
    if not DROPS.search(head) and not GOES.search(head):        # "the second one, market day, go ahead and resume it"
        head += " " + next((x for x in parts[main + 1:] if (DROPS.search(x) or GOES.search(x)) and not set(DROPS.sub(" ", x).split()) - ROUND), "")
    drop, go = DROPS.search(head), GOES.search(head)
    if not drop and not go or re.search(r"\b(?:don't|do not|not|never)\b", head):
        return None
    if set(ROW.sub(" ", DROPS.sub(" ", head)).split()) - ROUND or MORE_ORDERS.search(tail) or DROPS.search(tail) and not drop:
        return None
    return "forget" if drop else "go", rows.pop()


class Jobs:
    DO, PAGE = {"jobs"}, ("jobs",)
    PROOF = "the job was looked at again"
    WHOLE = True                # "the second one, market day, go ahead": without the commas nobody can tell the number from the rest
    PROMPT = '{"do":"jobs"}  all he gave you to do: "are you done?", "what\'s open?"'
    SHORT = '''jobs: {"do":"jobs"} all he gave you to do: "are you done?"'''

    def __init__(self, host):
        self.host, self.pressed, self.stores = host, threading.Lock(), {}
        for name, rows, press in (("runs", self.runs, self.on_run), ("workers", self.workers, self.on_worker), ("agents", self.agents, self.on_agent), ("habits", self.habits, self.on_habit), ("line", self.line, self.on_line)):
            self.add(name, rows, press)

    def add(self, name, rows, press):
        """rows() gives the rows of that store, each with an id that no other store has. press(act, key, row) does "go", "stop" or "forget" with one of them and may give a sentence for him.
        key: what stands behind the first / of the id. A store never starts anything because it is listed."""
        self.stores[name] = rows, press

    # ---- each part, read --------------------------------------------------
    def part(self, name):
        return (getattr(self.host, "addons", None) or {}).get(name)

    def runs(self):
        if not (h := self.part("habits")):
            return
        for run in h.all_runs():
            s = course.look(run)
            if not s or not course.fresh(s):
                continue
            busy, open_, how = run is h.state["course"] and bool(h.on_way() or h.leading), course.open(s), s["how"]
            state = "working" if busy else "done" if not open_ else dict(paused="paused", stopped="stopped", failed="failed", late="failed", finished="failed").get(how, "cut")
            done, n, private = s["state"].count("done"), len(s["steps"]), hidden(run)
            text = run_name(s, private)
            why = dict(cut="TerpPilot was closed or ended in the middle", stopped="You stopped it", paused="You paused it", failed="It took too long" if how == "late" else "One step did not work").get(state, "")
            if s["why"] and not private and state == "failed":
                why = course.short(s["why"], 120)
            at = ""
            if state != "done":
                if s.get("led"):
                    at = f"{done} step{'s' * (done != 1)} checked"
                else:
                    at = f"step {s['at'] + 1} of {n}" + ("" if private else f", {course.short(s['steps'][s['at']], 60)}")
                    if state == "cut":
                        at += ". Have a look whether that one is done"
            yield dict(id="run/" + course.identity(run), state=state, text=text, why=why, at=at, when=s["when"], done=[] if private else [t for t, x in zip(s["steps"], s["state"]) if x == "done"], of=n - bool(s.get("led")),
                       can=[] if busy else (["go"] if open_ else []) + ["forget"])

    def workers(self):
        if not (team := self.part("workers")):
            return
        for x in list(team.all):
            if x.boss or x.ended and time.time() - x.ended > course.LONG:
                continue
            state = dict(queued="queued", needs_you="yours", done="done", stopped="stopped", failed="failed").get(x.state, "working")
            if x.state == "failed" and x.result.startswith("It was cut off"):
                state = "cut"
            why = dict(cut="TerpPilot was closed or ended in the middle", stopped="You stopped it", queued="It waits for a free place", yours="It needs a yes from you").get(state, "")
            if state in ("failed", "done") and not x.private:
                why = x.result
            yield dict(id="work/" + x.id, state=state, text="A private background agent" if x.private else f"Background agent {x.name}", why=course.short(why, 160), at="" if x.private or state != "working" else x.step, when=x.ended or x.begun or x.heard,
                       can=["go", "forget"] if state in ("cut", "failed", "stopped") and x.ask else ["forget"] if state == "done" or x.ended else ["stop"])

    def agents(self):
        if not (a := self.part("agents")):
            return
        now, keep = time.time(), 12 * 3600
        with a.lock:
            was = a.was or {}
            kept = [*was.get("kept", ()), *a.kept]
            waits = [x for x, _ in a.pending_answers()]
            answers = [*was.get("answers", ()), *a.answers.values()]
        for k in kept:
            if now - k["at"] < keep:
                yield dict(id=f"message/{a._draft_id(k)}", state="queued", text=f"A message to {a.meant_for(k)}", why="It has not gone out. It waits until that chat is open", at="", when=k["at"], can=["forget"])
        for x in waits:
            yield dict(id=f"answer/{x['_wait_id']}", state="working", text="An answer from one of your private chats" if a.veiled(x["conv"]) else f"An answer from {a.name(x['conv'])}", why="Your message went out, and I wait for the answer", at="", when=x["since"], can=["forget"])
        for x in answers:
            if not x["heard"] and now - x["at"] < keep:
                yield dict(id=f"heard/{x['conv']['app']}/{x['conv']['id']}", state="done", text="An answer from one of your private chats" if a.veiled(x["conv"]) else f"An answer from {a.name(x['conv'])}", why="You have not heard it yet", at="", when=x["at"], can=[])

    def habits(self):
        if not (h := self.part("habits")):
            return
        with h.lock:
            watches, plans, missed = list(h.state["watchers"]), list(h.state["schedules"]), list(h.state["missed"])
        for r in list(h.late.rows):
            why = dict(closed="I was closed when it was due", asleep="The PC slept when it was due", behind="Something else took too long", after="It was to come after a watch").get(r["why"], "")
            yield dict(id=f"late/{r['at']}/{r['ask']}", state="yours", text=r["ask"], why=why + f", at {clock(r['at'], True)}" * (r["why"] != "after"), at="", when=r["at"], can=["go", "forget"])
        asked = {r["ask"][:40] for r in h.late.rows}
        for at, text in missed:
            if time.time() - at < course.LONG and text[:40] not in asked:
                yield dict(id=f"missed/{at}", state="stopped", text=text, why="It was due while I could not do it", at="", when=at, can=["forget"])
        for x in watches:
            yield dict(id=f"watch/{x['id']}", state="working", text="A private watch" if x.get("private") else f"Watching for {x['what']}", why="", at="", when=x.get("since") or time.time(), can=["forget"])
        for x in plans:
            if not (x.get("days") or x.get("every")):
                yield dict(id=f"plan/{x['id']}", state="queued", text=x["request"], why=f"Planned for {h.when(x)}", at="", when=time.time(), can=["forget"])

    def line(self):
        s = getattr(self.host, "s", None)
        active, line, h = getattr(s, "active", None), getattr(s, "line", None), self.part("habits")
        if active and not self.asked(active) and not (h and (h.running or h.leading)):
            yield dict(id="now", state="working", text=active, why="", at=getattr(s, "did", "") or "", when=time.time(), can=[])
        for text, x in line.rows(False) if line else ():
            if not self.asked(text):
                yield dict(id=f"line/{id(x)}", state="queued", text=text, why="It waits behind what I am doing", at="", when=time.time(), can=["go", "forget"])

    def rows(self):
        """Every part on its own: one that is broken costs its rows and not the list."""
        out, missing = [], []
        for name, (read, _) in list(self.stores.items()):
            try:
                out += [dict(r, store=name) for r in read()]
            except Exception as e:
                missing.append(name)
                self.host.log("note", text=f"jobs, {name}: {e!r}"[:200])
        self.missing = missing
        return sorted(out, key=lambda r: (STATES.index(r["state"]), -r["when"]))[:LISTED]

    # ---- told ----------------------------------------------------------------
    def tell(self, rows, now=None):
        if not rows:
            return "Nothing is open: no job runs, waits or stopped." + " I could not look everywhere." * bool(self.missing)
        out, some = [], [r for r in rows if r["state"] != "done"][:TOLD] or rows[:TOLD]
        for r in some:
            n = rows.index(r) + 1
            detail = ". ".join(x[:1].upper() + x[1:] for x in (r["why"], r["at"]) if x)
            when = f", {ago(r['when'], now)}" if r["state"] in ("cut", "failed", "stopped", "paused", "done") else ""
            out.append(f"{n}. {course.short(r['text'], 90)}: {SAID[r['state']]}{when}." + f" {detail}." * bool(detail))
        rest = len(rows) - len(some)
        can = {x for r in some for x in r["can"]}
        nth = lambda act: next(k for k, v in course.ORDINALS.items() if v == rows.index(next(r for r in some if act in r["can"])) + 1)
        hint = f' Say "go on with the {nth("go")} one"' + f' or "forget the {nth("forget")} one".' * ("forget" in can) if "go" in can else ""
        return " ".join(out) + f" And {rest} more, on the page Routines." * bool(rest) + (hint + "." * (not hint.endswith("."))) * bool(hint) + " I could not look everywhere." * bool(self.missing)

    def listed(self):
        """The list, and from now on its numbers are the ones he means. runs.py takes the numbers of its own rows, and this file the others."""
        rows = self.rows()
        if h := self.part("habits"):
            h.expired()
        pointing.show(self.host, "jobs", ((r["id"], r["text"]) for r in rows), seconds=course.SOON)
        return rows

    missing = ()

    # ---- his words -------------------------------------------------------------
    def asked(self, text):
        h = self.part("habits")
        said = " ".join(words.clean(h.heard(text) if h and getattr(h, "sign", "") else text))
        return bool(ASKS.fullmatch(course.TAIL.sub("", course.HEAD.sub("", said, count=1)))) or not tongue.QUOTATION.search(text) and overall(said)

    def noted(self, goal, r):
        """After any other request a bare number is about that one, and no longer about this list."""
        if (s := pointing.current(self.host)) and s.kind == "jobs" and not self.asked(goal):
            pointing.noted(self.host, r)

    def around(self):
        """For the planner, with every request while there are any: only how many. Without it, it said that it had no record of what he had asked for."""
        n = len(self.rows())
        return f"What he gave you to do: {n} on your list. What you were doing, did, finished or have open for him, and one of them by its number: the jobs step, which reads the list to him. Never from memory, from a document or as a habit list. What he did himself in a program, a tab, a file, a print or an order is no such job." if n else ""

    def aside(self, text):
        """The list as one line, while something else is being done. Nothing is started or ended for it."""
        return self.tell(self.listed()) if self.asked(text) else ""

    def quick(self, text, window=None):
        if getattr(self.host, "by_phone", False):
            return None
        if (self.asked(text) or self.asked(reflex.plain(text))) and not theirs(text, window):
            if own := door.ask(self.host, "steps", "quick", reflex.plain(text), window, right=lambda x: x is None or isinstance(x, dict)):
                return own                      # he is in the middle of small steps, and they answer to these words too
            return Own(do="jobs", act="list", aloud=True)
        return pointing.quick(self.host, text, window, jobs_only=True)

    def serve(self, step, window=None):
        act = step.get("act") or "list"
        if act == "list":
            rows = self.listed()
            text = self.tell(rows)
            self.show()
            if not rows:
                return Outcome("unsure" if self.missing else "nothing", text)
            return Outcome("done", text, f"{len(rows)} jobs listed")
        if type(step) is not Own or getattr(self.host, "by_phone", False):
            raise Trouble("only he can say that a job goes on or is forgotten")
        pointing.check(self.host, step)
        name = pointing.current(self.host).names[step.index]
        if act == "forget":
            if not self.host.approve("Forget this job", name):
                raise Declined("the user said no, so the job stays")
            pointing.check(self.host, step)
        back = self.press(act, step["id"], name)
        pointing.used(self.host, step)
        return back

    def told(self, step):
        if step.get("act") == "forget" and str(step.get("id")).startswith("answer/"):
            return "Stop waiting for that reply"  # also shown when the selection went stale
        return dict(go="Going on with it", forget="Forgot that one").get(step.get("act"), "Your jobs")

    # ---- done by the part that has it ---------------------------------------------
    def press(self, act, one, expected=None):
        with self.pressed:                      # a double click is one
            row = next((r for r in self.rows() if r["id"] == one), None)
            if row is None or expected is not None and row["text"] != expected:
                raise Trouble("that one is finished or gone by now. Ask again what you were doing")
            if act not in row["can"]:
                raise Trouble("that one is still running" if row["state"] == "working" else "there is nothing to go on with there" if act == "go" else "that cannot be forgotten")
            back = self.stores[row["store"]][1](act, one.partition("/")[2], row)
        self.show()
        name = course.short(row["text"], 60)
        return back or (f"Going on with: {name}" if act == "go" else f"I stopped it: {name}" if act == "stop" else f"I forgot it: {name}")

    def on_run(self, act, key, row):
        h = self.part("habits")
        run = h.chosen_job(dict(job=key))
        if act == "forget":
            return h.forget_run(run)
        h.select(run)
        h.selected_job = key
        if run.get("led"):                      # pilot.py goes on with that one, as with his words
            threading.Thread(target=self.host.do, args=("go on with job " + key,), daemon=True).start()
            return None
        return h.pick_up("resume")

    def on_worker(self, act, key, row):
        team = self.part("workers")
        x = next(x for x in team.all if x.id == key)
        if act == "go":
            return x.tell("Go on from where you stopped. What is done already stays as it is.")
        return x.stop() if act == "stop" else team.dismiss(x)

    def on_agent(self, act, key, row):
        kind, what = row["id"].partition("/")[0], row["text"]
        self.part("agents").let_go(kind, key)
        return f"{what} does not go out any more" if kind == "message" else f"I do not wait for {what[:1].lower() + what[1:]} any more"

    def on_habit(self, act, key, row):
        h, kind = self.part("habits"), row["id"].partition("/")[0]
        if kind == "late":
            r = next(r for r in h.late.rows if f"{r['at']}/{r['ask']}" == key)
            h.late.now(r) if act == "go" else h.late.drop(r)
        elif kind == "missed":
            with h.lock:
                h.state["missed"] = [m for m in h.state["missed"] if str(m[0]) != key]
                h.jot()
        else:
            h.clicked(dict(do="remove", id=int(key)))

    def on_line(self, act, key, row):
        line = self.host.s.line
        x = next(x for _, x in line.rows(False) if str(id(x)) == key)
        line.first(x) if act == "go" else line.take(x)

    def cut(self):
        """For the bar right after a start: did the program end in the middle of something? Said once. What it was stands in the list, not here: others may see his screen."""
        h, runs = self.part("habits"), []
        if h and not h.unread:
            with h.lock:
                runs = [x for x in h.unfinished() if x.get("how") == "" and not (h.running or h.leading)]
                for x in runs:
                    x["how"] = "closed"
                if runs:
                    h.jot()
        return f"I was closed in the middle of {f'{len(runs)} things' if len(runs) > 1 else 'something'}. Nothing goes on by itself" if runs else ""

    # ---- the panel -----------------------------------------------------------------
    def show(self):
        self.host.push(t="jobs", do="list", rows=[dict({k: v for k, v in r.items() if k != "store"}, said=SAID[r["state"]]) for r in self.rows()], missing=bool(self.missing))

    def clicked(self, d):
        """A button in the panel. That is him."""
        if d.get("do") in ("go", "forget", "stop"):
            try:
                self.press(d["do"], str(d.get("id")))
            except Trouble as e:
                text = str(e)
                text = text[:1].upper() + text[1:] + "."
                self.host.push(t="jobs", do="trouble", id=d.get("id"), text=text)
                if str(d.get("id")).startswith("answer/"):
                    self.host.push(t="note", text=text)  # the row may already be gone
        self.show()

