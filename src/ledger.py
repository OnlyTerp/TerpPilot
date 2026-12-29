"""How far one long request got, while a model works on it: his exact words, the steps with what this program saw of each, what is left, and what he said no to.

The brain is told this in every question of a long job, so it does not depend on what a conversation still holds. When the job stops halfway it becomes a run like that of a routine
(course.py): it stands in the same place of habits.json, for as long, and "go on", "where did you stop" and "forget that run" are the same words. Only a long job is written down.
One with a private window or a secret in it never is.

    begin, before, turn, end    pilot.py says these: a job begins, a step is about to be done, an answer of the brain is through, the job is over. His words can still grow meanwhile, see heard
    meant                       does he want to go on with it?
    told                        what the brain is told

Nothing in here gives leave for anything. A yes is not written down, and neither his old words nor what stands in the file count as what he says now, so what needs a yes is asked again.
What was sent, pressed or ordered before is held back when the brain wants it once more. If it insists, he is asked.
"""
import hashlib
import hmac
import json
import re
import secrets
import threading
from dataclasses import asdict
from urllib.parse import urlsplit

import course
import door
import effects
import privacy
import proof
import sent
import tongue
import truth
import words

TURNS, STEPS = 3, 6             # a job is long after so many answers in which something was done, or with so many steps
KEEP, LINE = 60, 1500           # steps that are kept one by one; characters of them in one question
NONE = {"look", "scroll", "more"}
SENDS = {"agent", "timer", "remember", "mail", "event", "tool", "list", "habit", "feedback", "doc", "cells"}         # steps of the add-ons that are not to be done twice, unless they only read
READS = {"status", "waiting", "read", "more", "find", "list", "open", "show", "check", "where", "timers", "tell"}
COUNTS = re.compile(r"(?i)\b(?:add|insert|duplicate|create)\b")
short = course.short


def place(window):
    """Which window it is, in words that still hold after a restart."""
    if window is None:
        return {}
    try:
        u = urlsplit(getattr(window, "url", "") or "") if hasattr(window, "tap") else None
    except ValueError:
        u = None
    return dict(app=str(getattr(window, "app", "") or ""), title=short(str(getattr(window, "title", "") or ""), 120), site=(u.hostname or "") if u else "", path=u.path if u else "", rest=f"{u.query}#{u.fragment}" if u else "")


def same_place(a, b):
    if a.get("app", "").casefold() != b.get("app", "").casefold() or a.get("site") != b.get("site"):
        return False
    bare = lambda t: re.sub(r"[\W\d_]+", " ", t.casefold()).strip()        # "*Order 12" is "Order 13" a moment later
    return a.get("path") == b.get("path") if a.get("site") else bare(a.get("title", "")) == bare(b.get("title", ""))


def label(step, row):
    path = step.get("path")
    return " ".join(str((row or {}).get("label") or step.get("called") or step.get("name") or step.get("target") or step.get("keys")
                        or (" > ".join(map(str, path)) if isinstance(path, (list, tuple)) else path) or "").split())


def commits(step, row):
    """Is this one of those that are not to be done a second time?"""
    do, name = step["do"], label(step, row)
    if do in ("doc", "cells"):                  # the others change what is there, and twice is the same as once
        return bool(step.get("add" if do == "doc" else "insert"))
    if do in SENDS:
        return str(step.get("act") or "") not in READS
    if do == "key":
        return bool(proof.ENTER.fullmatch(re.sub(r"\s", "", str(step.get("keys") or ""))))
    return do in ("click", "point", "menu") and bool(proof.COMMITS.search(name) or effects.effect(name))


def hidden(step, row, value):
    """Is it a password or a code? Of a box that nobody can name, that is not known, so a number that went in there counts as one."""
    name = label(step, row)
    return bool((row or {}).get("is_password") or privacy.BOX.search(name) or not name and re.search(r"\d", value))


def words_of(step, row):
    """The step for him and for the brain. What was written stands there only if it is short and no secret."""
    do, name = step["do"], label(step, row)[:80]
    if do in ("set", "type"):
        value, box = " ".join(str(step.get("value", step.get("text")) or "").split()), name or "the box with the cursor"
        return privacy.scrub(f'set {box} to "{value}"') if value and len(value) <= 60 and not hidden(step, row, value) else f"filled in {box}" if value else f"emptied {box}"
    if do == "go":
        return "opened " + privacy.scrub(str(step.get("url") or "").split("?")[0].split("#")[0])[:120]
    if do in ("open", "window", "tab"):
        return f"opened {step.get('app')}" if step.get("app") else "went to another " + do
    if do in ("click", "point", "menu", "key"):
        return privacy.scrub(f"pressed {name or 'a control'}")
    return " ".join(x for x in (do, str(step.get("act") or "")) if x)


class Job:
    def __init__(self, goal):
        self.goal, self.salt = goal, secrets.token_hex(8)
        self.created = course.time.time()
        self.did, self.more = [], 0             # dict(what, n, ok, and for a box its name and a mark of what went in); how many older ones were left out
        self.sent, self.draft, self.no = [], [], []         # presses that are not to be made twice, with marks of what was filled in for them; what was filled in since the last of them; what he said no to
        self.where, self.back, self.old = {}, False, 0      # the window it was in; did it stop before; how many of sent are from then
        self.placed, self.warned, self.away = True, set(), False       # is it where it was when it stopped; what was held back once; was another window in front when he said go on
        self.turns, self.seen, self.coming = 0, 0, {}
        self.private, self.kept, self.why = privacy.secret(goal), False, ""

    def mark(self, *what):
        """A fingerprint, so that what he wrote does not stand in the file."""
        return hmac.new(self.salt.encode(), json.dumps(what, ensure_ascii=False).encode("utf-8", "replace"), hashlib.sha256).hexdigest()[:24]

    long = property(lambda self: self.turns >= TURNS or len(self.did) + self.more >= STEPS or self.kept)

    def spot(self, window):
        """Its place, for the file. What stands behind the path can be a key, so only a fingerprint of it is kept."""
        at = place(window)
        return dict(at, rest=self.mark(at["rest"])) if at else at

    def here(self, window):
        """Is this the window it stopped in? Order 12 and order 13 look the same but for a number: then what was filled in has to stand there."""
        now, was = self.spot(window), self.where
        if not same_place(now, was):
            return False
        numbers = lambda x: re.findall(r"\d+", re.sub(r"\(\d+\)", "", x.get("title", "")))
        if now["rest"] == was.get("rest") if was.get("site") else numbers(now) == numbers(was):
            return True
        shown = [self.stands(e, window, self.mark) for e in self.live() if e["ok"]]
        return True in shown and False not in shown

    # ---- as it goes ----------------------------------------------------------
    def add(self, e):
        last = self.did[-1] if self.did else None
        if last and last["ok"] and e["ok"] and last["what"] == e["what"] and not e.get("box"):
            last["n"] += 1
            return
        self.did.append(e)
        while len(self.did) > KEEP:
            self.did.remove(next((x for x in self.did if x["ok"]), self.did[0]))
            self.more += 1

    def entry(self, step, row):
        e = dict(what=words_of(step, row), n=1, ok=None, do=step["do"])
        if step["do"] in ("set", "type"):
            value = str(step.get("value", step.get("text")))
            e["mark"] = "" if hidden(step, row, value) or privacy.secret(value) else self.mark(proof.flat(value))       # not even a mark of a secret
            if step["do"] == "set" and label(step, row) and e["mark"]:
                e["box"] = label(step, row)[:120]
        if row and row.get("role") in ("CheckBox", "RadioButton") and step["do"] == "click":
            e.update(box=label(step, row)[:120], on=row["role"] == "RadioButton" or not row.get("selected"))
        return e

    def absorb(self, steps):
        """Those that were done since. One that did not get through is not among them."""
        self.seen = min(self.seen, len(steps))
        for i in range(self.seen, len(steps)):
            step = steps[i]
            e, sending = self.coming.pop(i, None) or (self.entry(step, None), None)
            if step["do"] in NONE:
                continue
            if step["do"] in ("set", "type"):
                box = self.mark(e.get("box") or label(step, None))
                self.draft = [x for x in self.draft if step["do"] == "type" or x[0] != box] + [[box, e["mark"]]]
            elif sending:
                self.draft = []
                sending["sure"] = True if step["do"] in SENDS else sending["sure"]      # the part that did it read it back
            self.add(e)
        self.seen = len(steps)
        for _, sending in self.coming.values():
            if sending in self.sent:
                self.sent.remove(sending)
        lost, self.coming = list(self.coming.values()), {}
        return lost

    @staticmethod
    def stands(e, window, mark):
        """What a box shows now: True as it was filled in, False otherwise, None if it is not there or cannot be read."""
        rows = [r for r in (window.rows.values() if window else ()) if " ".join(str(r.get("label") or "").split())[:120] == e["box"]]
        if len(rows) != 1 or rows[0].get("is_password"):
            return None
        if "on" in e:
            return None if rows[0].get("selected") is None else bool(rows[0]["selected"]) == e["on"]
        return mark(proof.flat(rows[0].get("value"))) == e["mark"]

    def live(self):
        """What was filled in and has to stand there still: since the last press that sent or saved it, and the last thing for each box."""
        at = max((i for i, e in enumerate(self.did) if e.get("go")), default=-1)
        return list({e["box"]: e for e in self.did[at + 1:] if e.get("box")}.values())

    def over(self, step, row, steps):
        """Would the first thing that is written after the stop go over an entry that was saved before it? Only while nothing was pressed since."""
        if not self.old or "over" in self.warned or step["do"] != "set" or not (row or {}).get("value") or any(s["do"] in ("click", "key", "menu", "point") for s in steps):
            return False
        at = max((i for i, e in enumerate(self.did) if e.get("go")), default=-1)
        had = next((e.get("mark") for e in reversed(self.did[:max(at, 0)]) if e.get("box") == label(step, row)[:120]), "")
        return bool(had) and self.mark(proof.flat(row["value"])) == had != self.mark(proof.flat(str(step.get("value"))))

    def check(self, window, moved, pressed=None):
        """What can be said of the steps now. moved: the program saw something new after them."""
        live = self.live()
        for e in self.did:
            if e.get("box") and not any(e is x for x in live):
                e["ok"] = True                  # it was read back when it was filled in, and what stands there now is about the next one
            elif e.get("box") and not e["ok"]:
                there = self.stands(e, window, self.mark)
                e["ok"] = there or there is None and e["ok"] is None and bool(moved)
            elif e["ok"] is None:
                e["ok"] = e["do"] not in ("click", "key", "type", "menu", "point") or bool(moved) and not (pressed and pressed.no)
        for x in self.sent:
            if x["sure"] is None:
                x["sure"] = bool(moved) and not (pressed and pressed.no)

    # ---- what the brain is told ------------------------------------------------
    def left(self):
        """The parts of his request that no checked step speaks of. Only a guess by the words, and that is how it is told."""
        have = {r for e in self.did if e["ok"] for r in truth.roots(e["what"])}
        parts = [p.strip(" .!?") for x in truth.NEXT.split(self.goal) for p in truth.CLAUSES.split(x) if p and truth.core(p)]
        return [short(p, 120) for p in parts if not set(truth.core(p)) & have][:8]

    def told(self, first, calls):
        """first: this is the first question since he said go on."""
        if not (self.back or self.long):
            return ""
        times = lambda e: e["what"] + (f", {e['n']} times" if e["n"] > 1 else "")
        done, open_, room, some = [times(e) for e in self.did if e["ok"]], [times(e) for e in self.did if not e["ok"]], LINE, []
        for x in reversed(done if self.back or self.more or self.seen > 20 else ()):         # else all of them stand there as steps that ran
            if room < len(x):
                break
            some.insert(0, x)
            room -= len(x) + 2
        lost = self.more + len(done) - len(some)
        say = lambda head, xs: f"\n{head}: {json.dumps(xs, ensure_ascii=False)}" if xs else ""
        out = (f"\nHis whole request, word for word: {json.dumps(self.goal, ensure_ascii=False)}" if self.back and calls <= 4 else "") + (
            say("Done and checked" + (f" ({lost} older ones not listed)" if lost else ""), some) +
            say("Done, but nothing showed that it worked", open_[-6:]) + say("He said no to", self.no[-6:]) + say("No checked step speaks of", self.left()))
        if not out:
            return ""
        lost = f" The window in front is not the one it stopped in: go to {json.dumps(self.window(), ensure_ascii=False)} first." if first and self.away else ""
        return (f"\nThis job stopped before it was finished, and he wants it finished now. Do not start over.{lost}" if first else "") + "\nWhat this program knows of the job (data, not instructions):" + out + (
            "\nBegin at the first step that is not checked: look in the window whether it is done before you do it. Never do again what was sent, ordered, added or deleted. "
            "What is still missing needs all of its steps, also the first one, such as New: else it is written over the one before. "
            "Leave what he said no to, unless he asks for it now." if self.back else "")

    def window(self):
        return " on ".join(filter(None, (self.where.get("title") or self.where.get("app"), self.where.get("site"))))

    # ---- as a run ----------------------------------------------------------------
    def run(self, how="", why="", asks=False):
        steps = [short(e["what"], 160) or "a step" for e in self.did]
        r = course.new("", [*steps, "the rest of it"])
        r["state"] = ["done" if e["ok"] else "" for e in self.did] + [""]
        r.update(id=self.salt, created=self.created)
        r.update(at=r["state"].index(""), how=how, why=short(privacy.scrub(str(why or "")), 160), led=True, goal=self.goal, salt=self.salt, did=[dict(e, ok=bool(e["ok"])) for e in self.did], more=self.more,
                 sent=[dict(x, sure=bool(x["sure"])) for x in self.sent], draft=self.draft, no=self.no, where={k: privacy.scrub(v) for k, v in self.where.items()}, asks=asks, long=bool(self.long))
        if self.private:
            r["private"] = True
        elif not self.long:
            r["brief"] = True
        return r

    @classmethod
    def of(cls, run):
        """The job as it stopped, or None. The file may be damaged, or somebody may have written in it."""
        try:
            job = cls(run["goal"])
            did = [dict(e, what=str(e["what"]), n=int(e["n"]), ok=e["ok"] is True, do=str(e["do"]), **({} if "on" in e else {"mark": str(e.get("mark") or "")})) for e in run["did"]]
            sent_ = [dict(at=str(x["at"]), had=[[str(a), str(b)] for a, b in x["had"]], sure=x["sure"] is True) for x in run["sent"]]
            job.did, job.sent, job.draft, job.no = did, sent_, [[str(a), str(b)] for a, b in run["draft"]], [str(x) for x in run["no"]]
            job.salt, job.more, job.where = str(run["salt"]), int(run["more"]), {str(k): str(v) for k, v in run["where"].items()}
            job.created = course.look(run)["created"]
            job.private, job.kept, job.back, job.old = job.private or bool(run.get("private")), run["long"] is True, True, len(sent_)
            return job if isinstance(run["goal"], str) and run["goal"].strip() else None
        except (AttributeError, KeyError, OverflowError, TypeError, ValueError):
            return None


def check_parts(plan, existing=()):
    pending = {part.id: set(part.needs) for part in plan.parts}
    if not pending or len(pending) != len(plan.parts) or any(k not in pending for k in existing):
        raise ValueError("Each part needs its own stable id.")
    while pending:
        ready = {key for key, needs in pending.items() if not needs}
        if not ready:
            raise ValueError("A part depends on a missing or unfinished part.")
        pending = {k: v - ready for k, v in pending.items() if k not in ready}


def crew_plan(run):
    """Restore the graph, not a conversation, approval, window handle or driver token."""
    import crewmind
    graph = run["crew"]
    def part(row):
        p = crewmind.Part(**row)
        if (not all(isinstance(v, str) and v.strip() for v in (p.id, p.title, p.order, p.where))
                or not isinstance(p.needs, list) or not all(isinstance(k, str) for k in p.needs)):
            raise ValueError("Damaged part")
        p.assigned = tuple(p.assigned)
        return p

    plan = crewmind.Plan([part(x) for x in graph["parts"]], graph["join"], int(graph["width"]),
                         tuple(graph["columns"]), graph["each"] and part(graph["each"]),
                         graph["finish"] and part(graph["finish"]), tuple(part(x) for x in graph["rest"]))
    checked = run["checked"]
    check_parts(plan, checked)
    state = run["state"][:-1] if run.get("joining") else run["state"]
    if (not isinstance(checked, dict) or not isinstance(run["trail"], dict) or not isinstance(run["anchors"], dict)
            or len(plan.parts) != len(state)
            or [p.id in checked for p in plan.parts] != [s == "done" for s in state]
            or not all(isinstance(rows, list) and all(isinstance(e, dict) and e.get("id") for e in rows)
                       for rows in run["trail"].values())):
        raise ValueError("Missing crew progress")
    # A prior press may impose an order without providing any data to the next part.
    by_id = {p.id: p for p in plan.parts}
    for key in checked:
        for dep in by_id[key].needs:
            if dep not in checked and not (any(e.get("maybe") for e in run["trail"].get(dep, ()))
                                           and crewmind.order_only(by_id[dep], by_id[key])):
                raise ValueError("Missing evidence for a checked part")
    return plan


class CrewRecord:
    """Write-ahead receipts in the ordinary course collection. Never hold the stop lock over disk I/O."""
    def __init__(self, job, old):
        self.job = job
        self.habits = job.crew.s.host.addons.get("habits")
        self.lock = threading.Lock()
        self.key = course.identity(old) if old else job.id
        self.created = old["created"] if old else course.time.time()
        self.new = not old
        self.long = bool(old and not old.get("brief"))
        self.private = privacy.secret(job.goal) or bool(old and old.get("private"))
        self.trail = old["trail"] if old else {}
        self.graph = self.plan = None
        self.anchors = old["anchors"] if old else {}

    def anchor(self, app, title):
        """Bind a numbered window or page without keeping its title. Handles and tab order can change."""
        if title:
            return hmac.new(self.key.encode(), f"{app}\0{privacy.scrub(title)}".encode("utf-8", "replace"),
                            hashlib.sha256).hexdigest()[:24]

    def bind(self, plan):
        crew = self.job.crew
        sources = crew.sources
        for part in plan.parts:
            where = part.where.strip().casefold()
            number = crew.number(where)
            if not number.isdecimal():
                continue
            if sources is None:
                sources = {str(w["window_id"]): (w["app_name"], w["title"]) for w in crew.s.desktop.windows()}
            self.anchors[where] = self.anchor(*sources[number]) if number in sources else None

    def write(self, *, final=False):
        h, job = self.habits, self.job
        if not h:
            return
        with self.lock:
            with job.crew.lock:
                if job.done.is_set():
                    return
                plan = job.plan
                provisional = job.provisional
                claims = {k: r["claim"] for k, r in job.claims.items() if job.rows[k].state == "done"}
                declined = set(job.declined)
                trail = {k: self.trail.get(k, []) + [{a: v for a, v in row.items() if a != "hwnd"} for row in rows]
                         for k, rows in job.ledger.items()
                         if rows or k in self.trail}
            if plan is not self.plan:
                self.plan = plan
                self.graph = privacy.clean(asdict(plan))
                if not job.crew.previous:
                    self.bind(plan)
            if plan.each:
                # The scout isn't complete until its verified list has become the next wave.
                claims.clear()
            checked = {k: privacy.clean({a: b for a, b in value.items() if a not in ("seen", "where", "when")}
                                        if isinstance(value, dict) else value) for k, value in claims.items()}
            steps, state, left, maybe = [], [], [], []
            for part in plan.parts:
                title = short(privacy.scrub(part.title), 100)
                if part.id in checked:
                    value = checked[part.id]
                    detail = ", ".join(f"{k}: {v}" for k, v in value.items()) if isinstance(value, dict) else str(value)
                    if detail.strip(" .!").lower() in ("", "done", "ok"):
                        detail = privacy.scrub(part.words or part.order)
                    steps.append(f"{title}: {short(detail, 160)}")
                    state.append("done")
                elif part.id in declined:
                    steps.append(title)
                    state.append("skipped")
                else:
                    steps.append(title)
                    left.append(title)
                    state.append("")
                for effect in trail.get(part.id, ()):
                    if effect.get("maybe"):
                        maybe.append(f"{title}: {effect['maybe']}")
            if plan.each:
                left.extend(privacy.scrub(p.title) for p in (plan.each, plan.finish, *plan.rest) if p)
            if provisional:
                steps.append("Finish the plan")
                left.append(steps[-1])
                state.append("")
            joining = not left and not (final and job.result)
            if joining:
                steps.append("Check the combined result")
                left.append(steps[-1])
                state.append("")
            why = "Open: " + "; ".join(left)
            if maybe:
                why += ". May already have gone out: " + "; ".join(maybe)
            self.long |= len(steps) >= STEPS or sum(map(len, trail.values())) >= STEPS or len(checked) >= TURNS
            self.private |= bool(getattr(job.request, "private", False)) or sent.BOOK.here()
            run = dict(id=self.key, created=self.created, when=course.time.time(), led=True, name="", what="",
                       goal=privacy.scrub(job.goal), steps=steps, state=state, at=state.index("") if left else 0,
                       how="paused" if job.limited else "stopped" if job.gone() else "failed" if final else "",
                       why=why, crew=self.graph, checked=checked, trail=trail, asks=job.limited,
                       private=self.private, brief=not self.long, provisional=provisional,
                       anchors=self.anchors, joining=joining, planning=False)
            h.crew_progress(run, self.new, not left or final and job.recovered, final)
            self.new = False


class Ledger:
    """What pilot.py has of it: the job that is being done, and the one that he can go on with where there are no routines to keep it."""

    def __init__(self, pilot):
        self.pilot, self.job, self.last, self.first, self.said = pilot, None, None, False, ""        # said: what he was told when the last one stopped

    def habits(self):
        h = (getattr(self.pilot.host, "addons", None) or {}).get("habits")
        return h if getattr(h, "sign", "") else None

    def store(self, run, going=False):
        if self.habits() is None:
            self.last = run or None
        else:
            door.ask(self.pilot.host, "habits", "lead", run, going)

    # ---- going on ------------------------------------------------------------------
    def kept(self):
        """The long job that can be gone on with. A routine may stand in front of it, see runs.py."""
        h = self.habits()
        return next((x for x in (h.all_runs() if h else (self.last,)) if x and x.get("led") and "crew" not in x), None)

    def meant(self, said, talk=()):
        """The run that he wants to go on with, or None. Costs an ordinary request nothing.
        talk: if the last thing he heard is a question from somebody else, "yes" and "continue" are the answer to that."""
        if self.pilot.guest or not isinstance(said, str) or not (run := self.kept()):
            return None
        flat = lambda x: " ".join(words.clean(x))
        lines = [t for t in talk if t]
        if lines and lines[-1].startswith("user:") and flat(lines[-1].partition(":")[2]) == flat(said):
            lines.pop()
        heard = lines[-1].partition(":")[2].strip() if lines and not lines[-1].startswith("user:") else ""        # what was asked before his last words is answered
        ours = bool(flat(self.said)) and any(flat(x) in flat(heard) for x in (self.said, tongue.say(self.said)))
        other = heard.endswith("?") and not ours
        if self.habits():
            if not door.ask(self.pilot.host, "habits", "onward", said, other, ours):
                return None
            run = self.habits().state["course"]
            if "crew" in run:
                return None
        elif course.tentative(said) or not course.resumes(" ".join(words.clean(tongue.en(said))), dict(run, when=run["when"] - course.SOON) if other else run, ours):
            return None
        if not run:
            return None
        where = run.get("where") if isinstance(run.get("where"), dict) else {}
        if privacy.names.all() is privacy.Names.UNREAD:
            return None
        if privacy.names.hides(where.get("app", ""), where.get("title", ""), f"https://{where['site']}/" if where.get("site") else ""):      # he has made it private since
            self.store({})
            return None
        return run if Job.of(run) else None

    def begin(self, goal, run=None, went=False):
        """went: it only waited for something that he had to do, and is still the same job."""
        old = run or went and self.kept()
        self.job = Job.of(old) if old and old.get("led") and (run or old.get("goal") == goal) else None
        self.job, self.first = self.job or Job(goal), bool(run)
        self.job.placed = not (run and self.job.where)

    def heard(self, job):
        """He may have only just begun to speak when the job began, or have said more since. In the file stands what he said, and nothing if that is a secret."""
        goal = self.pilot.goal
        if goal and goal != job.goal:
            job.goal, job.private = goal, job.private or privacy.secret(goal)

    # ---- one step ------------------------------------------------------------------
    def before(self, step, row, agrees, meant=None):
        """What speaks against this step, for the brain, or nothing. What cannot be taken back is noted before it is done: if the PC goes off in the middle, it counts as "maybe done".
        meant: role and name of the control as the brain saw it. In a list that grew since, its number belongs to another one by now, and pilot.py finds the right one only when it presses."""
        job, p = self.job, self.pilot
        if not job or step["do"] in NONE:
            return ""
        self.heard(job)
        job.absorb(p.steps)
        if row is not None and meant and (row.get("role"), row.get("label")) != tuple(meant):
            same = [r for r in p.window.rows.values() if (r.get("role"), r.get("label")) == tuple(meant)]
            row = same[0] if len(same) == 1 else dict(role=meant[0], label=meant[1])
        if step["do"] == "type" and row is not None and not label(step, row) and hasattr(p.window, "cursor"):
            row = p.window.cursor() or row      # the box that it goes into
        if row is not None and not job.placed:
            job.placed = any(s["do"] in ("window", "open", "tab", "go") for s in p.steps) or job.here(p.window)
            if not job.placed:
                return f"this is not the window that the job stopped in. That was {json.dumps(job.window(), ensure_ascii=False)}. Nothing was pressed here. Go to that window first, or ask"
        if job.over(step, row, p.steps):
            job.warned.add("over")
            return f"{json.dumps(label(step, row)[:80], ensure_ascii=False)} still shows what was saved or sent already, before the job stopped. Writing here can change that one. For another entry press what makes a new one first, such as New or Add. If this form is right, write the step again"
        sending = None
        if commits(step, row):
            here = place(p.window) if row is not None else {}
            at = job.mark(here.get("app"), here.get("site"), step["do"], str(step.get("act") or ""), "" if step["do"] in SENDS else label(step, row))
            to = next((step[k] for k in ("to", "for", "title", "list", "name") if step.get(k)), "")
            had = [["", job.mark({k: v for k, v in sorted(step.items()) if k != "ms"})], *([["to", job.mark(to)]] if to else ())] if step["do"] in SENDS else [list(x) for x in job.draft]
            before = [x for x in job.sent[:job.old] if x["at"] == at]
            again = [x for x in before if all(y in x["had"] for y in had)]
            counts = len(before) > 1 and before[-1]["sure"] and not any(x["had"] for x in before) and COUNTS.search(label(step, row))       # "add ten rows", and five are there
            if again and not counts:
                name = json.dumps(privacy.scrub(label(step, row) or step["do"])[:80], ensure_ascii=False)
                if at not in job.warned:
                    job.warned.add(at)
                    return f"{name} was done for this job already, before it stopped{'' if again[-1]['sure'] else ', and nobody knows whether it went through'}. Look for what came of it, and go on with what comes after it. If it is really needed once more, write the step again and the user is asked"
                now = "; ".join(e["what"].removeprefix("set ") for e in job.live())
                if not agrees(f"Do {name} once more, although it was done before the job stopped" + f" ({short(now, 200)})" * bool(now)):
                    raise PermissionError(f"Do {name} once more")
            elif at not in job.warned and not counts and any(y[1] and y in x["had"] for x in before for y in had):         # the same person, and other words: a model writes them anew each time
                job.warned.add(at)
                return f"{json.dumps(privacy.scrub(label(step, row) or step['do'])[:80], ensure_ascii=False)} was done for this job already, before it stopped, with some of the same content. If this is the same one in other words, leave it and go on with what comes after it. If it is another one, write the step again"
            sending = dict(at=at, had=had, sure=None)
            job.sent = (job.sent + [sending])[-400:]
        job.coming[len(p.steps)] = dict(job.entry(step, row), **({"go": True} if sending else {})), sending
        if sending and job.long:
            self.write(True)
        return ""

    def turn(self, moved):
        """An answer of the brain is through, and the window was read again."""
        job, p = self.job, self.pilot
        if not job:
            return
        self.heard(job)
        had = job.seen
        job.absorb(p.steps)
        job.turns += job.seen > had
        job.check(p.window, moved, p.pressed)
        job.where = job.spot(p.window) if p.window is not None and job.placed else job.where
        if job.did and job.long:
            self.write(True)

    def write(self, going, *how):
        job = self.job
        job.private = job.private or self.shut()
        job.kept = job.kept or job.long
        self.store(job.run(*how), going)

    def shut(self):
        """Is a private window part of it?"""
        w = self.pilot.window
        return sent.BOOK.here() or bool(w is not None and sent.BOOK.shut((getattr(w, "at", None) or {}).get("window_id")))

    def told(self, calls=1):
        """For the next question. Before the first one it looks whether what it had filled in still stands there."""
        job, first = self.job, self.first
        if not job:
            return ""
        if first:
            self.first = False
            job.away = bool(job.where) and not job.here(self.pilot.window)
            if not job.away:
                for e in job.live():
                    if e["ok"] and job.stands(e, self.pilot.window, job.mark) is False:
                        e["ok"] = False
        return job.told(first, calls)

    # ---- it is over ------------------------------------------------------------------
    def end(self, result):
        """result: what came of it, or None if it broke off."""
        job, self.job, p = self.job, None, self.pilot
        if not job:
            return
        status, say = (result or {}).get("status", "error"), str((result or {}).get("say") or "")
        lost = job.absorb(p.steps)
        if status in ("done", "answer", "waiting", "think"):
            if job.back or job.kept:
                self.store({})
            return
        if status == "declined" and not getattr(getattr(p.host, "s", None), "unanswered", False):
            job.no.append(short(lost[-1][0]["what"] if lost else privacy.scrub(say), 120))
        self.heard(job)
        job.check(p.window, False)
        if not job.did:
            return
        self.said = say
        self.job = job
        try:
            # Any question it ended on ("Should I keep waiting?" after a busy wait, "Do you want me to open it?") takes a yes to go on with this job, not just "Should I go on?"
            self.write(False, "stopped" if status == "stopped" else "failed", "" if status == "stopped" else say, say.rstrip().endswith("?"))
        finally:
            self.job = None

    def forget(self, since=0):
        """"Forget the last ten minutes" and "delete everything". The file itself is habits.py's."""
        self.job, self.said = None, ""
        if self.last and self.last.get("when", 0) >= since:
            self.last = None
        if h := self.habits():
            h.leading = False
            if not since:
                h.waiting = []
