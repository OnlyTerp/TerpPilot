"""The board beside the bar: every agent he has running, one line each, and first whoever waits for him.

It keeps no list of its own. The rows come from the agent lists (agentqueue.py), the chats in his apps (agents.py) and TerpPilot's own workers (workers.py).
Whatever stands on it was counted here or is told as somebody's word: tests that an agent ran are "says the agent", those this program ran are "seen by TerpPilot".
What agents write is shown as text and is never an instruction. Approvals are not given here: they stay on the cards at the bar and in the apps themselves.
It looks around only while it is open, and never spends more than a small share of one processor core on it.
"""
import re
import threading
import time
import winreg
from collections import Counter
from pathlib import Path

import access
import agentqueue
import deeds
import pc
import privacy
import queuegit as git
from agent_connect.core import DONE, NEEDS_YOU, WORKING, ConnectError, when
from agent_connect.hub import plain

LOOK = 5                # seconds between two looks at the apps
SHARE = .005            # of one core: so much may the reading of chats and folders take, one after the other
BUSY = .5               # seconds: more than this is waiting for a slow disk, and not work
FEW = 6                 # up to so many each line tells the files as well, see MANY in ui/board.html. With more only the open one does, so only there they are counted
AGAIN = 20              # seconds: a chat or a folder that changes all the time is not read sooner again
ENDED = 3600            # so long somebody who is through stands on it
LINGER, EMPTY = 60, 8   # seconds until it goes when nothing runs any more; and when there was nothing from the start
ALIVE = {"waits", "working", "starting", "lost"}
OF_QUEUE = {"starting": "starting", "checking": "working", "working": "working", "stopping": "working", "waiting": "waits", "question": "waits", "unknown": "lost",
            "queued": "next", "limited": "next", "done": "done", "joined": "done", "red": "failed", "clash": "failed", "failed": "failed", "stopped": "stopped"}
NOTES = {"stopping": "Asked to stop", "limited": "Held back, the provider reported a limit", "red": "Its tests failed when I tried to join it", "clash": "It clashes with what is joined already",
         "failed": "It ended with an error", "unknown": "I lost track of it"}
OF_WORK = {"queued": "starting", "working": "working", "needs_you": "waits", "done": "done", "failed": "failed", "stopped": "stopped"}


def light():
    """Are his apps light?"""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return winreg.QueryValueEx(key, "AppsUseLightTheme")[0] == 1
    except OSError:
        return False


def claimed(msgs):
    """The last test run that stands in a chat: the agent's word, however sure it sounds."""
    for m in reversed(msgs):
        if m["role"] == "command" and (t := deeds.tally(m["text"][-12000:])) and t[1]:
            return dict(by="agent", failed=t[0], ran=t[1], at=when(m.get("at")))


def seen(team, folder, stamps):
    """A run of this program's own checker on a copy of just these files, or nothing."""
    for x in reversed(team.all if team else ()):
        if x.looks and x.state == "done" and x.named == folder and x.looks.get("seen") == stamps:
            for command, code, output in reversed(x.runs):
                if re.search(r"\bin[\\/]", command) and code is not None and (t := deeds.tally(output)) and t[1] and bool(code) == bool(t[0]):
                    return dict(by="seen", failed=t[0], ran=t[1], old=False)


def permission(conv):
    """Does it wait for a yes to a step? That is given on its card or in its own app, never typed here."""
    return bool(conv.get("_request") or conv["app"] == "t3" and len(conv.get("_binding") or ()) == 2 and conv["_binding"][1])


def life(conv):
    """When it last did anything that left a trace: what its app says, or the file its chat is written to."""
    at = when(conv.get("updated"))
    try:
        return max(at, Path(conv["_path"]).stat().st_mtime) if conv.get("_path") else at
    except OSError:
        return at


class Board:
    def __init__(self, owner, names):
        self.owner, self.names, self.lock = owner, names, threading.RLock()
        self.on, self.wake, self.thread = False, threading.Event(), None
        self.at, self.facts, self.own = {}, {}, {}      # key -> what stands behind that line; key -> what was read for it; one of our own workers -> its steps, and when they changed
        self.told, self.known, self.idle, self.had = None, None, 0.0, False
        self.eye = ""                                   # the line he opened last
        self.rest = 0.0                                 # until then nothing is read, so that it stays cheap

    # ---- opening and closing ----------------------------------------------
    def show(self, *, keyboard=False):
        """Never takes the keyboard, unless he asked for just that with its key."""
        with self.lock:
            self.on, self.idle, self.told, self.known, self.rest, self.had = True, 0.0, None, None, 0.0, False
            if not self.thread or not self.thread.is_alive():
                self.wake.clear()
                self.thread = threading.Thread(target=self.watch, daemon=True)
                self.thread.start()
        self.owner.host.shell("open-board")
        self.tell(self.owner.session_cache(), looking=True)     # what is known at once, the newest right behind it
        if keyboard:
            self.push(do="keyboard")
        self.wake.set()

    def hide(self):
        with self.lock:
            was, self.on = self.on, False
        self.wake.set()
        if was:
            self.push(do="leave")
            self.owner.host.shell("close-board")

    def key(self, inside=False):
        """The key for it: there and gone again. inside: the one that takes the keyboard along."""
        self.show(keyboard=inside) if inside or not self.on else self.hide()

    def close(self):
        self.on = False
        self.wake.set()

    def push(self, **m):
        self.owner.host.push(t="board", **m)

    # ---- looking ----------------------------------------------------------
    def watch(self):
        while self.on and not self.owner.off.is_set():
            self.wake.clear()
            try:
                self.known = self.owner.look()
                if self.on:
                    self.tell(self.known)
            except Exception as e:                      # one app that answers strangely does not end it
                self.owner.host.log("note", text=f"agentboard: {e!r}"[:200])
            end = time.monotonic() + LOOK
            while self.on and not self.wake.is_set() and (left := end - time.monotonic()) > 0:
                if self.known and self.learn():
                    self.tell(self.known)
                    continue
                self.wake.wait(min(left, max(.05, self.rest - time.monotonic()) if self.wants()[0] else left))

    def wants(self):
        """(line, what to do for it, whether that cannot wait). First the one he has just opened, then what nobody has read yet or what is in another state now, such as waiting for him.
        The rest takes its turn, the longest ago first. Counting files is dear, git is started for it: only for the lines that tell the number."""
        now, turn = time.monotonic(), []
        for key, a in sorted(self.at.items(), key=lambda x: x[0] != self.eye):
            if not a["conv"] or a["state"] in ("next", "starting"):
                continue
            f = self.facts.get(key)
            if not f or f["mark"][0] != a["mark"][0]:
                return key, "read", True
            counts = (key == self.eye or len(self.at) <= FEW) and f["counted"] != a["mark"] and self.folder(a)
            if counts and f["counted"] is None:
                return key, "count", True
            if now - f["at"] > AGAIN and (counts or f["mark"] != a["mark"]):
                turn.append((f["at"], key, "read" if f["mark"] != a["mark"] else "count"))
        return (*min(turn)[1:], False) if turn else ("", "", False)

    def learn(self):
        """Reads one chat, or counts its files. After what could have waited it rests so long that all of this together stays small."""
        key, do, urgent = self.wants()
        if not (a := self.at.get(key)) or not urgent and time.monotonic() < self.rest:
            return False
        start = time.perf_counter()
        fact = dict(self.facts.get(key) or dict(ask="", began=0, files=None, claim=None, seen=None, last=0, counted=None), at=time.monotonic(), **({"mark": a["mark"]} if do == "read" else {"counted": a["mark"]}))
        try:
            fact.update(self.read(a) if do == "read" else self.count(a, fact))
        except (ConnectError, pc.Trouble, OSError, ValueError, KeyError):
            pass                                        # what is not known is not shown
        self.facts[key] = fact
        if not urgent:
            self.rest = time.monotonic() + min(BUSY, time.perf_counter() - start) / SHARE
        return True

    def read(self, a):
        owner, conv, out = self.owner, a["conv"], {}
        msgs = [m for m in owner.said_in(conv, last=60, full=True) if m["text"].strip()]
        if his := next((m for m in reversed(msgs) if m["role"] in ("user", "inbox")), None):
            out["began"] = when(his.get("at"))
        if a["state"] in ("waits", "done"):
            asks = owner.asks(conv, msgs)               # a permission is no question to answer here
            out["ask"] = asks.removeprefix("It asks: ") if asks.startswith("It asks: ") and asks.endswith("?") and not permission(conv) else ""
        return dict(out, claim=claimed(msgs))

    @staticmethod
    def folder(a):
        """Where it works, if it is there alone: a folder that others write in as well shows nobody's count."""
        return git.tree(a["pack"], a["n"]) if a["pack"] else a["conv"]["extra"] if not a["shared"] and re.match(r"[A-Za-z]:[\\/]", str(a["conv"].get("extra") or "")) else None

    def count(self, a, fact):
        """The files that are different since its work began, as git and the disk have them. With as few programs started as can be: one agent of twenty is counted at a time."""
        out = {}
        if a["pack"]:
            folder, base, began = self.folder(a), a["pack"]["base"], 0
            if git.identity(folder) != a["job"]["tree"]:
                return dict(files=None)
        else:
            began = fact["began"]
            if not began:
                return dict(files=None)
            if fact.get("since") != began:
                folder = deeds.home(a["name"], a["conv"]["extra"])
                out = dict(since=began, home=folder, base=(deeds.git(folder, "rev-list", "-1", f"--before={int(began)}", "HEAD") or "").strip())
            folder, base = out.get("home") or fact["home"], out.get("base", fact.get("base"))
        said = deeds.git(folder, "status", "--porcelain=v2", "--branch", "-z", "--no-renames", "--untracked-files=all", "--ignore-submodules=all")
        if said is None or not base:
            return dict(out, files=None)
        rows = said.split("\0")
        head = next((x.removeprefix("# branch.oid ") for x in rows if x.startswith("# branch.oid ")), "")
        kept = fact.get("kept") if fact.get("kept", ("",))[0] == (base, head) else ((base, head), frozenset(
            (deeds.git(folder, "diff", "--no-ext-diff", "--no-textconv", "--no-renames", "--name-only", "-z", base, head) or "").split("\0")) - {""} if head != base else frozenset())
        loose = {x.split(" ", 10 if x[0] == "u" else 8)[-1] if x[0] != "?" else x[2:] for x in rows if x[:2] in ("1 ", "u ", "? ")}
        stamps = {x: deeds.stamp(folder / x) for x in kept[1] | loose if not deeds.SKIP & set(x.split("/")[:-1])}
        stamps = {x: at for x, at in stamps.items() if x in kept[1] or not at or at >= began - 2}        # his own changes from before are not its work
        return dict(out, kept=kept, files=len(stamps), last=max(stamps.values(), default=0), seen=seen(getattr(self.owner.host, "workers", None), folder, stamps))

    # ---- the lines --------------------------------------------------------
    def rows(self, got, now=None):
        """All of them as the page gets them, and what stands behind each, for a click."""
        owner, now, out, at = self.owner, time.time() if now is None else now, [], {}
        live = {(r["app"], r["id"]): r for a in got if a["ok"] for r in a["rows"]}
        views, taken = {}, set()
        for a in got:
            if a["ok"] and a["app"] in ("hermes", "t3", "omp", "tern"):
                views |= {(a["app"], i): v[1] for i, v in owner.listed(a)[1].items()}
        folders = Counter(str(r.get("extra") or "").casefold() for r in live.values() if r["state"] in (WORKING, NEEDS_YOU))

        def line(key, name, app, state, *, conv=None, pack=None, n=0, job=None, note="", began=0, since=0, sign=0, can=(), place=""):
            mark = state, sign
            at[key] = dict(conv=conv, pack=pack, n=n, job=job, state=state, mark=mark, name=name, shared=bool(conv) and folders[str(conv.get("extra") or "").casefold()] > 1)
            fact = self.facts.get(key) or {}
            ask = fact.get("ask", "") if state in ("waits", "done") and fact.get("mark") == mark else ""
            if state == "done" and ask:                 # it is through with this turn, and its last word is a question
                state, note = "waits", ""
            can = ["answer"] * bool(state == "waits" and ask) + can
            joined = {"joined": 0, "red": None}.get((job or {}).get("state"), "")
            tests = fact.get("seen") or fact.get("claim")
            if tests and "at" in tests:
                tests = dict(by="agent", failed=tests["failed"], ran=tests["ran"], old=0 < tests["at"] < fact["last"])
            tests = tests if joined == "" else dict(by="seen", failed=0 if joined == 0 else 1, ran=None, old=False)
            files = fact.get("files")
            if files is None and pack and n in owner.queue.files.get(pack["key"], {}):         # the list has counted them by itself
                files = len(owner.queue.files[pack["key"]][n])
            at[key].update(ask=ask, view=views.get((conv["app"], conv["id"])) if conv else None)
            out.append(dict(key=key, n=len(out) + 1, name=name, app=app, place=place, state=state, ask=ask, note=note, began=began or fact.get("began") or 0, since=since, sign=sign,
                            files=files, shared=at[key]["shared"], tests=tests, can=can))

        for pack in owner.queue.lists:
            states = [OF_QUEUE[j["state"]] for j in pack["jobs"]]
            if owner.queue.hidden(pack) or not ALIVE & set(states) and now - pack["at"] > ENDED:
                continue
            paused = pack["key"] not in owner.queue.armed
            for n, job in enumerate(pack["jobs"], 1):
                conv, state, was = live.get((pack["app"], job.get("id"))), OF_QUEUE[job["state"]], job["state"]
                if conv and Path(conv.get("extra") or ".") != git.tree(pack, n):
                    conv = None
                if conv:
                    taken.add((conv["app"], conv["id"]))
                    if was == "question" and conv["state"] == WORKING:      # he answered it somewhere else
                        state = "working"
                    if was in ("checking", "working") and conv["state"] == NEEDS_YOU:      # the list hears of it a little later
                        state = "waits"
                can = ["look"] * bool(conv and "tree" in job) + ["open"] * bool(conv) + ["stop"] * (was in ("checking", "working", "waiting", "queued", "limited"))
                if state == "next" and paused and "next" not in states[:n - 1]:
                    can.insert(0, "start")
                line(f"q/{pack['key']}/{n}", job["task"], self.names[pack["app"]], state, conv=conv, pack=pack, n=n, job=job, note=NOTES.get(was, ""), began=when(job.get("began")), since=when(job.get("at")),
                     sign=life(conv) if conv else 0, can=can, place=Path(pack["root"]).name)
        for (app, ident), r in live.items():
            state = {NEEDS_YOU: "waits", WORKING: "working", DONE: "done"}.get(r["state"])
            if not state or (app, ident) in taken or r["status"] == "closed" or state == "done" and now - when(r.get("updated")) > ENDED:
                continue
            key, here = f"c/{app}/{ident}", ident in owner.hooks
            can = ["look"] * bool(re.match(r"[A-Za-z]:[\\/]", str(r.get("extra") or ""))) + ["open"] + ["stop"] * (app == "hermes" and bool(r.get("_live_turn")))
            line(key, r["title"], self.names[app], state, conv=r, since=when(r.get("updated")), sign=life(r), can=can, note="It asks for your OK on the card at the bar" if here and state == "waits" else "",
                 place=r.get("place") or (re.split(r"[\\/]", str(r["extra"]).rstrip("\\/"))[-1] if r.get("extra") and app != "grok" else ""))
        team = getattr(owner.host, "workers", None)
        for x in list(team.all if team else ()):
            state = OF_WORK.get(x.state, "lost")
            if x.boss or x.private or state in ("done", "failed", "stopped") and now - (x.ended or 0) > ENDED:
                continue
            did = x.steps, x.tokens, x.step
            if self.own.get(x.id, (None,))[0] != did:
                self.own[x.id] = did, now if x.id in self.own or x.state in ("working", "needs_you") else x.ended or 0
            key = "w/" + x.id
            line(key, x.name, "TerpPilot", state, note="It asks on the card at the bar" if state == "waits" else x.result[:160] if state == "failed" else "", began=x.begun or 0, since=x.ended or self.own[x.id][1],
                 sign=self.own[x.id][1], can=["open"] * (state == "done" and bool(x.files)) + ["stop"] * (state in ("working", "starting", "waits")))
            out[-1]["files"] = len(x.files) if x.files else None
        self.at = at
        self.facts = {k: v for k, v in self.facts.items() if k in at}
        self.own = {k: v for k, v in self.own.items() if "w/" + k in at}
        return out

    def tell(self, got, looking=False):
        with self.lock:
            if not self.on:
                return
            now, rows = time.time(), self.rows(got)
            for r in rows:                              # to a tenth of a minute: a page that is told less often draws less often
                r["name"], r["ask"] = privacy.scrub(r["name"])[:200], r["ask"][:600]
            runs = any(r["state"] in ALIVE for r in rows)
            self.had |= runs
            say = dict(rows=rows, looking=looking and not rows, light=light(), size=access.wants["size"], contrast=access.wants["contrast"])
            if say != self.told:
                self.told = say
                self.push(do="rows", now=now, **say)
            if runs or looking:
                self.idle = 0.0
                return
            self.idle = self.idle or now
            if now - self.idle < (LINGER if self.had or rows else EMPTY):
                return
        self.hide()

    # ---- what he does on it -----------------------------------------------
    def clicked(self, d):
        act, key = d["do"].removeprefix("board "), str(d.get("key") or "")
        if act == "ready":                              # the page is up, or came back after a crash
            self.told = None
            return self.tell(self.known or self.owner.session_cache(), looking=self.known is None) if self.on else self.owner.host.shell("close-board")
        if act == "close":
            return self.hide()
        if act == "see":
            self.eye = key
            if (f := self.facts.get(key)) and time.monotonic() - f["at"] > AGAIN:
                f["counted"] = None                     # he looks at just this one now
            return self.wake.set()
        if act not in ("answer", "look", "jump", "open", "stop", "start"):
            return
        a, says = self.at.get(key), {}
        try:
            if not a:
                raise pc.Trouble("That one is not here any more")
            says = getattr(self, act)(a, d) or {}
            ok = True
        except (pc.Trouble, ConnectError, OSError) as e:
            ok, says = False, dict(text=plain(e).rstrip(".") + ".")
        self.push(do="told", act=act, key=key, ok=ok, **says)
        self.wake.set()

    def answer(self, a, d):
        """He typed this himself, for this one question. It goes only if that question still stands."""
        text = str(d.get("text") or "").strip()
        if not text or not a["conv"] or not a["ask"] or d.get("ask") != a["ask"][:600]:
            raise pc.Trouble("It asks something else by now. Nothing was sent")
        owner, conv = self.owner, a["conv"]
        ref = owner.typed(conv["app"], conv["id"], a["view"], text)
        if a["pack"]:
            owner.queue.answered(a["pack"], a["job"], ref)
        self.facts.pop(next((k for k, v in self.at.items() if v is a), ""), None)

    def look(self, a, d, jump=False):
        if not a["conv"]:
            raise pc.Trouble("I cannot see that chat right now")
        text = self.owner.changed(a["conv"], review=True, jump=jump)
        return dict(text=text, jump=not jump and (getattr(self.owner, "reviewed", None) or [None])[0] == self.owner.digest_identity(a["conv"]))

    def jump(self, a, d):
        return self.look(a, d, jump=True)

    def open(self, a, d):
        if a["conv"]:
            conv = a["conv"]
            self.owner.clicked(dict(do="open", app=conv["app"], id=conv["id"], view=a["view"]))
        else:
            self.owner.host.workers.clicked(dict(do="open", id=str(d["key"])[2:]))

    def stop(self, a, d):
        owner = self.owner
        if a["pack"]:                                   # asks on the usual card, as when he says it
            return dict(text=owner.queue.handle(agentqueue.Request("stop", a["n"]), None, owner.local_cancellation(), pack=a["pack"]))
        if a["conv"]:
            owner.cancel_hermes(a["conv"])
        else:
            owner.host.workers.clicked(dict(do="stop", id=str(d["key"])[2:]))

    def start(self, a, d):
        owner = self.owner
        return dict(text=owner.queue.handle(agentqueue.Request("next"), None, owner.local_cancellation(), pack=a["pack"]))

