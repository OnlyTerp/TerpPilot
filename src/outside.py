"""Other programs may use the PC through TerpPilot: Claude Code, Codex, a script. They ask through terppilot.py; this is the side that decides.

What holds for all of them:
- Off until he turns it on in the settings. Only from this PC, and only with the key that is made at that moment.
- They go through the same checks as his own requests, and none of their words count as his. So whatever has to be asked is asked, always,
  on the same card, with their name on it. There is no way to answer that card from here.
- He comes first. The moment he wants something, what they are doing ends, and it is not started again by itself.
- They never see TerpPilot's own windows, what it knows about him, or a password manager.
"""
import json
import queue
import re
import secrets
import threading
import time

import brain as brains
import pilot
from pilot import DESK, GOING, SYSTEM, TerpPilot, Stop, wording

VERBS = {"look", "act", "check", "task"}
FRAMES = {"back", "forward", "reload", "maximize", "minimize", "restore", "move"}       # of what "pc" can do: only the window's own things
PRIVATE = re.compile(r"1password|bitwarden|keepass|lastpass|dashlane|proton ?pass|nordpass|enpass|authenticator|credential", re.I)
# Where another agent asks its own user for permission. An agent must not press that button for itself.
AGENTS = re.compile(r"claude|codex|cursor|antigravity|chatgpt|copilot|windsurf|grok|devin|terp ?code|^code\.exe|gemini", re.I)
AGENT_SITES = re.compile(r"//(?:[\w-]+\.)*(?:claude\.ai|claude\.com|chatgpt\.com|grok\.com|devin\.ai|gemini\.google\.com|github\.com/settings)\b", re.I)
FIRM = re.compile(r"\b(allow|approve|accept|agree|always|yes|confirm|grant|trust|enable|disable|unlock|turn (?:on|off)|sign (?:in|up)|log ?in|continue with|connect)\b", re.I)
GUEST = """

These goals do not come from the user but from another program on this PC. It cannot talk to the user, and neither can you: ask means asking that program.
- Do what the goal says and nothing beyond it. "say" goes back to that program: the result it asked for, in one or two sentences, and nothing else you happen to see.
- Not available: think, remember, forget, feedback, undo, timer, sound and media. What needs thought is that program's own job, so answer with what the window shows."""
WAITING = 6             # requests in line, from everybody together


def name(who):
    """How a program is called on his screen. It says so itself, so it can not call itself him, or TerpPilot."""
    who = " ".join(re.sub(r"[^\w .+-]", " ", str(who or "")).split())[:24]
    return who if who and not re.search(r"(?i)\b(?:terp|terppilot|terp ?pilot|terp|user|you|me|owner|windows|system)\b", who) else "Another program"


class Job(queue.Queue):
    """One request. The work thread treats it like the way back of a typed request: what comes of it is put in."""

    def __init__(self, who, verb, ask):
        super().__init__()
        self.who, self.verb, self.ask, self.id = who, verb, ask, secrets.token_hex(4)
        self.text = str(ask.get("goal") or "") if verb == "task" else "; ".join(str(s.get("do")) for s in ask.get("steps") or []) if verb == "act" else verb
        self.state, self.result, self.done, self.halted, self.at = "in line", None, threading.Event(), False, time.time()

    def put(self, r):
        if not self.done.is_set():
            self.result, self.state = r, r["status"]
            self.done.set()


class Jobs(queue.Queue):
    """The requests for the work thread. His own ones end whatever another program is doing."""
    first = staticmethod(lambda: None)

    def put(self, item, *more):
        if not isinstance(item[3], Job):
            self.first()
        super().put(item, *more)


class Given:
    """Stands where the brain stands, but only hands on the steps that the other program wrote."""
    long, name, kill = 10 ** 9, "steps", staticmethod(lambda: None)

    def __init__(self, steps, seen, job):
        self.steps, self.seen, self.job, self.first = list(steps), seen, job, True

    def ask(self, text, on_text=None, picture=None):
        trouble = re.match(r"Problem: (.*?)\. The steps after it did not run\.\n", text, re.S)
        out, first, self.first = [], self.first, False
        if trouble:
            out = [dict(do="fail", say=trouble[1])]
        for s in [] if out else list(self.steps):
            if s.get("id") is not None and s["do"] not in GOING:
                why = self.moved(s["id"]) if first else "the ids belong to the window from before; look at the new one first"
                if why:
                    out = [dict(do="fail", say=why)]
                    break
            out.append(s)
            self.steps.pop(0)
            if s["do"] in GOING:                # opens something else, so what comes after it is a round of its own
                break
        else:
            out = out or [dict(do="answer", say="")]
            if out[-1]["do"] not in ("answer", "fail"):
                out.append(dict(do="look"))
        on_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in out))

    def moved(self, id):
        """Is that id still the control it was when the other program looked?"""
        was, now = self.seen.get(id), self.window().rows.get(id)
        if was is None:
            return f"there was no control with id {id} when you looked; look first"
        if now is None or wording(now) != was:
            return "the window changed since you looked, so nothing was done; look again"


class Outside:
    def __init__(self, session):
        self.s, self.seen, self.known, self.waiting = session, {}, {}, queue.Queue()
        self.now, self.brain, self.goals, self.lock = None, None, 0, threading.Lock()
        session.jobs.first = self.make_way
        threading.Thread(target=self.feed, daemon=True).start()

    # ---- the door ---------------------------------------------------------
    def ask(self, d):
        """One call from another program. Gives an answer after `wait` seconds at the latest; a longer job is asked about again by its number."""
        who, verb = name(d.get("who")), str(d.get("verb"))
        try:
            wait = max(0.0, min(float(d.get("wait", 45)), 55))
        except (TypeError, ValueError):
            wait = 45.0
        if verb == "stop":
            return self.stop(who)
        if verb == "check" and d.get("job"):
            job = self.known.get(str(d["job"]))
            if job is None or job.who != who:
                return dict(status="fail", say="There is no such job.")
            job.done.wait(wait)
            return self.tell(job)
        wrong = self.wrong(verb, d)
        if wrong:
            return dict(status="fail", say=wrong)
        job = Job(who, verb, d)
        with self.lock:
            if sum(not j.done.is_set() for j in self.known.values()) >= WAITING:
                return dict(status="busy", say="Too much is waiting already. Try again later.")
            self.known[job.id] = job
            for old in [k for k, j in self.known.items() if j.done.is_set() and time.time() - j.at > 1800]:
                del self.known[old]
        self.waiting.put(job)
        job.done.wait(wait)
        return self.tell(job)

    def wrong(self, verb, d):
        if verb not in VERBS:
            return "The verbs are look, act, check, stop and task."
        if verb == "task" and not (isinstance(d.get("goal"), str) and 0 < len(d["goal"].strip()) <= 4000):
            return "A task needs a goal in plain words, up to 4,000 characters."
        if verb == "act":
            steps = d.get("steps")
            if not isinstance(steps, list) or not 0 < len(steps) <= 20 or not all(isinstance(s, dict) for s in steps):
                return "act needs a list of 1 to 20 steps."
            return next((why for s in steps if (why := self.barred(s))), None)

    def tell(self, job):
        if job.done.is_set():
            return job.result
        return dict(status=job.state, job=job.id, say=dict([("in line", "Something else comes first."), ("waiting for the user", "The user has to say yes or no on their own screen. Nobody else can.")]).get(job.state, "Still at it.")
                    + f' Ask again with check and job "{job.id}".')

    def stop(self, who):
        """A program ends what it asked for itself, nothing else."""
        mine = [j for j in self.known.values() if j.who == who and not j.done.is_set()]
        for j in mine:
            self.end(j)
        return dict(status="done", say=f"Stopped {len(mine)}." if mine else "Nothing of yours was running.")

    def end(self, job):
        job.halted = True
        if job is not self.now:
            return job.put(dict(status="stopped", say="Stopped before it began."))
        if self.s.terppilot.guest is self:
            self.s.terppilot.halted = True
        p = self.s.pending
        if p and p.get("who"):
            self.s.answer(False, "stopped")

    def make_way(self):
        """He wants something, so he gets the PC."""
        if self.now:
            self.end(self.now)

    # ---- one after the other, and never in his way ------------------------
    def feed(self):
        s = self.s
        while True:
            job = self.waiting.get()
            while not job.done.is_set() and not self.free(job.verb in ("look", "check")):
                time.sleep(.05)
            if job.done.is_set():
                continue
            self.now = job
            s.jobs.put((s.epoch, job.text, [], job))
            job.done.wait()
            self.now = None

    def free(self, only_looks):
        s = self.s
        if s.terppilot is None or s.active or s.pending or s.trying or not s.jobs.empty():
            return False
        return only_looks or s.state != "live" or not (s.ears.talking or s.speaking or s.playing) and time.perf_counter() - s.wrote > 1.5

    def visit(self, job):
        """On the work thread, in place of a request of his. His planner is set aside meanwhile, with all it knows."""
        s, own, more, start = self.s, self.s.terppilot, self.s.desktop.more, time.perf_counter()
        g = TerpPilot(s.hands, None, lambda what, chosen: self.approve(job, what, chosen), s.on_step)
        g.host, g.roll, g.clear, g.services, g.guest = s.host, own.roll, own.clear, own.services, self
        shown = f"{job.who}: {job.text}"[:300]
        s.desktop.more, job.state = None, "running"
        if job.verb in ("act", "task"):
            s.terppilot, s.active = g, shown
            s.push(t="working", text=shown)
        try:
            r = getattr(self, job.verb)(job, g)
        except Stop as e:
            r = dict(status="fail", say=str(e))
        except Exception as e:
            s.log("note", text=f"outside: {e!r}"[:300])
            r = dict(status="error", say=brains.plainly(e) if isinstance(e, (brains.Down, brains.Refused)) else "Something broke inside TerpPilot.")
        s.terppilot, s.desktop.more, s.active = own, more, None
        took = round(1000 * (time.perf_counter() - start))
        if job.halted or r["status"] == "stopped":
            n = len(g.steps) if job.verb in ("act", "task") else 0
            r = dict(status="stopped", say="The user needed the PC, or stopped this. " + (f"{n} step{'s' * (n != 1)} had already run. Look before you go on." if n else "Nothing was changed."))
        if job.verb in ("act", "task"):         # the program is told what to do next, he only what happened
            ran = f"{r.get('ran', 0)} step{'s' * (r.get('ran', 0) != 1)} done"
            s.push(t="result", status=r["status"], text=f"{job.who}: {dict(done=ran if job.verb == 'act' else '', stopped='stopped').get(r['status']) or r['say'] or 'done'}"[:300], ms=took)
        self.note(job, r, took)
        job.put(r)

    def approve(self, job, what, chosen):
        job.state = "waiting for the user"
        try:
            return not job.halted and self.s.approve(what, chosen, job.who)
        finally:
            job.state = "running"

    def note(self, job, r, took):
        """What others did here, for him to read. No window's contents."""
        try:
            self.s.data.mkdir(parents=True, exist_ok=True)
            path = self.s.data / "agents.jsonl"
            if path.exists() and path.stat().st_size > 2_000_000:
                path.replace(path.with_suffix(".old.jsonl"))
            with open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps(dict(at=time.strftime("%Y-%m-%d %H:%M:%S"), who=job.who, verb=job.verb, asked=job.text[:300], status=r["status"], ms=took), ensure_ascii=False) + "\n")
        except OSError as e:
            self.s.log("note", text=f"agents.jsonl: {e}")

    # ---- what they may do -------------------------------------------------
    def barred(self, step):
        """Why another program may not use this step, or nothing."""
        do = step.get("do")
        if do in pilot.ACTIONS or do in GOING:
            return None
        if do == "pc":
            return None if str(step.get("act")).replace("_", " ") in FRAMES else f"other programs may not use {step.get('act')!r}"
        owner = self.s.host.owner(do)
        return None if owner and do in getattr(owner, "OPEN", ()) else f"other programs may not use the step {do!r}"

    def risk(self, step, window):
        """What he is asked on top of what he would be asked for his own requests."""
        do, row = step["do"], window.rows.get(step.get("id")) or {}
        label = row.get("label") or step.get("target") or step.get("keys") or ""
        if do != "scroll" and (AGENTS.search(window.app or "") or AGENT_SITES.search(getattr(window, "url", "") or "")):
            return f'{dict(click="Press", key="Press", point="Press").get(do, "Type")} "{pilot.whole(step.get("value") or step.get("text") or label)}" in {window.app or "another agent"}'
        if do in ("click", "point") and row.get("role") not in ("Text", "Edit") and len(label) <= 80 and FIRM.search(label):
            return label
        return None

    def window(self, job, last=True):
        """The window a request is about: the one it names, the one this program looked at last, or the one in front."""
        d, want = self.s.desktop, job.ask.get("window")
        if want is None:
            found = last and job.who in self.seen and self.seen[job.who][0] or d.current()
        elif isinstance(want, int) or str(want).isdigit():
            found = d.view(int(want))
        else:
            hits = [x for x in d.windows() if str(want).casefold() in f"{x['app_name']} {x['title']}".casefold()]
            if len(hits) != 1:
                raise Stop(f"{len(hits) or 'no'} windows fit {str(want)[:60]!r}; use its number")
            found = d.at(hits[0])
        if found is None:
            raise Stop("no window is open in front")
        if not pilot.native.is_window(found.at["window_id"]):
            raise Stop("that window is closed; look again")
        if not d.allowed(found.at["pid"]) or PRIVATE.search(f"{found.app} {getattr(found, 'title', '')}"):
            raise Stop("that window is private")
        return found

    def view(self, job, window):
        """What a window shows, and remembered, so its ids are only good for as long as they mean the same."""
        self.seen[job.who] = (window, {i: wording(r) for i, r in window.rows.items()})
        return window.describe()

    # ---- the verbs --------------------------------------------------------
    def look(self, job, g):
        w = self.window(job, last=False).read()
        if PRIVATE.search(f"{w.app} {w.title}"):
            raise Stop("that window is private")
        listed = [x for x in self.s.desktop.describe(w).splitlines() if not PRIVATE.search(x)]
        r = dict(status="done", say="", view=self.view(job, w) + "\n" + "\n".join(listed))
        if job.ask.get("picture"):
            shot = self.s.hands.call("get_window_state", **w.at, include_accessibility_tree=False, max_image_dimension=1500)
            r["picture"] = shot["image"] if shot["ok"] else None
        return r

    def act(self, job, g):
        w, seen = self.window(job), self.seen.get(job.who, (None, {}))
        if seen[0] is None or seen[0].at != w.at:
            seen = (w, {})
        steps = job.ask["steps"]
        g.brain = Given(steps, seen[1], job)
        g.brain.window = lambda: g.window
        r = g.run(job.text, w, sum(s["do"] in GOING for s in steps) + 3, self.s.desktop)
        n = len(g.steps)
        done = r["status"] in ("answer", "done")
        out = dict(status="done" if done else r["status"], ran=n, say=f"{n} step{'s' * (n != 1)} ran. Whether that is what you wanted, the view below shows." if done else f"{r['say']} ({n} of {len(steps)} steps ran)")
        try:                                    # how it is now, which saves the next look
            if g.window is not None:
                hasattr(g.window, "tap") and g.window.settle()
                out["view"] = self.view(job, g.window.read())
        except Stop:
            self.seen.pop(job.who, None)        # it closed
        return out

    def check(self, job, g):
        """Does the window show this? Waits a little for it, and touches nothing."""
        w, until = self.window(job), time.perf_counter() + max(0.0, min(float(job.ask.get("seconds") or 0), 20))
        want = dict(shows=str(job.ask["shows"])) if job.ask.get("shows") else dict(gone=str(job.ask["gone"])) if job.ask.get("gone") else None
        while True:
            w.read()
            holds = want is None or w.holds(want)
            if holds or job.halted or time.perf_counter() > until:
                break
            time.sleep(.15)
        return dict(status="done", holds=holds, say="" if want is None else "Yes." if holds else "No.", view=self.view(job, w))

    def task(self, job, g):
        """A whole goal in plain words. It gets a planner of its own, that knows nothing from his conversations."""
        w = None if job.ask.get("window") is None and self.s.desktop.current() is None else self.window(job, last=False)
        for again in (False, True):
            if self.brain is None or self.goals >= 12 or self.brain.gone():
                old, self.brain, self.goals = self.brain, None, 0
                if old:
                    old.kill()
                extra = [pilot.cleandoc(a.PROMPT) for a in self.s.host.addons.values() if getattr(a, "OPEN", None)]
                self.brain = brains.make("brain", "\n\n".join([SYSTEM + DESK] + extra) + GUEST)
            g.brain, self.goals = self.brain, self.goals + 1
            r = g.run(job.text, w, 8, self.s.desktop)
            if not r.get("broke"):
                break
            self.goals = 99                     # a broken session never gets a second question
            if again or not r["untouched"] or job.halted or not brains.lost(self.brain, r["broke"]):
                break
        return dict(status=dict(answer="done", unproven="unverified").get(r["status"], r["status"]), ran=len(g.steps), say=r["say"],
                    steps=[{k: v for k, v in s.items() if k in ("do", "id", "name", "keys", "url", "app", "way", "path")} for s in g.steps])

    def close(self):
        if self.brain:
            self.brain.kill()


# ---- the key ---------------------------------------------------------------
def key(data, new=False):
    """The key other programs need. It is made when he turns this on, and gone when he turns it off."""
    path = data / "agents.key"
    if new and not path.exists():
        data.mkdir(parents=True, exist_ok=True)
        path.write_text(secrets.token_urlsafe(32), "utf-8")
    try:
        return path.read_text("utf-8").strip()
    except OSError:
        return ""


def fits(given, data):
    """Is this the key?"""
    real = key(data)
    return bool(real) and secrets.compare_digest(str(given).encode(), f"Bearer {real}".encode())
