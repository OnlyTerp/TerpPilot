"""One list of what runs, waits, stopped and is done, and a program that is killed in the middle of five steps. The real Habits, Workers and Agents with their files; the brain, the windows and the apps are made up.

    python lab/jobs_test.py [part ...]      parts: killed rows buttons answers words broken references

killed: this file starts itself once more as "the program", and ends it with TerminateProcess in the middle of step three. What it had sent stands in a file that only the send writes."""
from here import LAB, ROOT, SCRATCH
import json, os, shutil, subprocess, sys, threading, time
from collections import deque
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
sys.coinit_flags = 0
import course, jobs, late, pointing, privacy, reflex, workers
from habits import Habits
from outcome import Outcome
from pc import Trouble

HOME = Path(SCRATCH) / f"jobs-{os.getpid()}" if sys.argv[1:2] != ["program"] else Path(sys.argv[2])
STEPS = ["open Notes", "write the list", "send the list to Sam", "open the calendar", "close Notes"]
failed = []


def check(name, good, more=""):
    print("PASS" if good else "FAIL", name, "" if good else f"| {more!r}"[:900], flush=True)
    good or failed.append(name)


def until(test, wait=8):
    end = time.monotonic() + wait
    while not (got := test()) and time.monotonic() < end: time.sleep(.02)
    return got


class Host:
    """What the parts ask of the real one. A request is done by do(); "send" goes into sent.txt."""
    by_phone, asked = False, ""

    def __init__(self, name, hang=""):
        self.data, self.addons, self.said, self.desktop, self.hang = HOME / name, {}, "yes", None, hang
        self.data.mkdir(parents=True, exist_ok=True)
        self.pushed, self.told, self.did = [], [], []
        self.s = Fake(active=None, jobs=Fake(queue=deque(), mutex=threading.Lock()), epoch=1, secrets=[], unanswered=False)
        self.s.line = late.Line(self.s); self.s.host = self

    def push(self, **d): json.dumps(d); self.pushed.append(d)
    def log(self, *a, **k): pass
    def say(self, text, **k): self.told.append(text)
    def know(self, text): pass
    def quote(self, text): self.told.append(text)
    def approve(self, *a, **k): return True

    def do(self, text, **more):
        self.did.append(text)
        if self.hang == "before " + text: self.halt()
        if text.startswith("send"):
            with open(self.data / "sent.txt", "a", encoding="utf-8") as f: f.write(text + "\n")
        return dict(status="done", say="Done.", steps=[dict(do="click")])

    def halt(self):
        (self.data / "here").touch(); time.sleep(60)


def begin(name, hang=""):
    host = Host(name, hang)
    host.addons["habits"] = Habits(host); host.addons["jobs"] = jobs.Jobs(host)
    return host, host.addons["habits"], host.addons["jobs"]


def say(host, text):
    """His words, the way the program takes them: the list first, then the routines."""
    host.said = text
    for name in ("jobs", "habits"):
        if step := host.addons[name].quick(text, None):
            try: return host.addons[name].serve(step, None)
            except Trouble as e: return f"trouble: {e}"
    return None


def program(name, hang):
    host, h, _ = begin(name, hang)
    h.start("", [(x, None, None) for x in STEPS]); time.sleep(60)


def killed():
    """The view after a crash. What may be sent a second time is decided by the part that goes on, not here: ledger_test.py, and its yes is asked again."""
    name = "killed"
    p = subprocess.Popen([sys.executable, __file__, "program", str(HOME), name, f"before {STEPS[2]}"])
    there = until(lambda: (HOME / name / "here").exists(), 40); p.kill(); p.wait(10)
    out = lambda: (HOME / name / "sent.txt").read_text("utf-8").splitlines() if (HOME / name / "sent.txt").exists() else []
    check("the program was killed at step 3 of 5, before the message went out", there and not out(), out())
    host, h, j = begin(name); time.sleep(1.2)
    check("  after the start nothing runs by itself", not host.did and not h.running, host.did)
    note = j.cut(); check("  the bar gets one line, without what it was, and only once", note.startswith("I was closed in the middle of something") and not j.cut(), note)
    text = say(host, "What was I doing?")
    check("  it is listed as cut off, with the reason, the step and a warning", all(x in text for x in ("cut off", "TerpPilot was closed", "Step 3 of 5, " + STEPS[2], "Have a look whether that one is done")), text)
    check("  and listing it starts nothing", not host.did and not h.running, host.did)
    back = say(host, "go on with the first one"); until(lambda: not h.running and len(host.did) >= 3)
    check("  go on begins at the right step, and what was done is left", host.did == STEPS[2:], (back, host.did)); check("  the message went out once", out() == [STEPS[2]], out())
    check("  and then it is done", until(lambda: j.rows()[0]["state"] == "done"), j.rows()); h.close()


NOTE = dict(light=False, lead=False, looks=None, details="", tries=0, grant=None, guide="", folder="", files=[], changed=[], kept=[], had=[], did=[], shut=False, open=[], said="look into it")


class App:
    """An app that is not there."""
    apps = {}
    def close(self): pass


def filled(name):
    """A profile in which every part has something: written as the parts write it, and read by them at the start."""
    import agents
    now = time.time(); data = HOME / name; data.mkdir(parents=True, exist_ok=True); work = data / "work"; (work / ".jobs").mkdir(parents=True)
    run = course.new("stream mode", ["open OBS", "mute Discord"]); run.update(state=["done", ""], at=1, how="paused", when=now - 120)
    led = dict(course.new("", ["set Name to \"web one\"", "the rest of it"]), led=True, goal="Order the cloud server and submit it", state=["done", ""], at=1, how="", why="", when=now - 60)
    (data / "habits.json").write_text(json.dumps(dict(routines={"stream mode": dict(steps=["open OBS", "mute Discord"])}, course=course.saved(led, run), next=9, late=[],
        watchers=[dict(id=4, kind="shows", what="the render", where="Blender", text="Finished", since=now)], missed=[[now - 300, "open the report, today at 9:00 AM"]],
        schedules=[dict(id=5, request="open my calendar", next=now + 7200), dict(id=6, request="read the news", next=now + 7200, days=[0, 1, 2, 3, 4, 5, 6], at="09:00")])), "utf-8")
    for i, state, result in (("aa", "working", ""), ("bb", "done", "The table is ready.")):
        (work / ".jobs" / f"{i}.json").write_text(json.dumps(dict(NOTE, id=i, name=dict(aa="pricing", bb="table")[i], ask="Compare the prices", state=state, result=result, begun=now - 500, ended=now - 400 if result else None, own=str(work / i), by=[1, 1.0], home=str(data))), "utf-8")
        os.utime(work / ".jobs" / f"{i}.json", (now - 400, now - 400))          # when the program ended
    codex = dict(app="codex", id="t1", title="Fix the login", place="web")
    (data / "agents_open.json").write_text(json.dumps(dict(kept=[dict(app="t3", name="docs thread", id="d1", text="Shorten it", answer=True, at=now - 50)],
        open=[dict(conv=codex, receipt=dict(text="Run the tests"), since=now - 30)], answers=[dict(conv=dict(codex, id="t2", title="Write the notes"), text="Written.", at=now - 20, pos=0, heard=False, told=0)])), "utf-8")
    host, h, j = begin(name)
    with patch.object(workers.Workers, "ready", lambda team: team.tools.set()): team = workers.Workers(host)
    team.recall(); host.addons["workers"] = team
    host.addons["agents"] = agents.Agents(host, App(), data / "agents_open.json")
    host.s.jobs.queue.append((1, "open the invoice", [], None))
    return host, h, j


def rows():
    host, h, j = filled("rows"); got = {r["text"]: r for r in j.rows()}
    want = {"Order the cloud server and submit it": ("cut", "1 step checked"), "Stream mode": ("paused", "step 2 of 2, mute Discord"), "Background agent pricing": ("cut", "ended in the middle"), "Background agent table": ("done", "The table is ready"),
            "A message to docs thread": ("queued", "has not gone out"), "Watching for the render": ("working", ""), "open my calendar": ("queued", "Planned for"), "open the report, today at 9:00 AM": ("stopped", "could not do it"), "open the invoice": ("queued", "behind what I am doing")}
    for text, (state, why) in want.items():
        r = got.pop(text, None); check(f"{text}: {state}", r and r["state"] == state and why in f"{r['why']}. {r['at']}", r)
    check("an answer that is waited for, and one he has not heard", sorted((r["state"], r["why"]) for r in got.values()) == [("done", "You have not heard it yet"), ("working", "Your message went out, and I wait for the answer")], got)
    check("what comes every day is no job", not any("news" in r["text"] for r in j.rows())); check("what stopped comes first, what is done last", [r["state"] for r in j.rows()] == sorted((r["state"] for r in j.rows()), key=jobs.STATES.index))
    check("nothing began by itself", not host.did and not h.running and not any(x.claude for x in host.addons["workers"].all), host.did)
    text = say(host, "what was I doing?"); check("aloud: five at most, how many more, and what he can say", text.count("cut off") == 2 and "6. " not in text and "more, on the page Routines" in text and 'Say "go on with the first one" or "forget the first one".' in text, text)
    host.s.active = "write the letter"; host.s.did = "Opened Word"; check("the request of this moment is in it", any(r["id"] == "now" and r["at"] == "Opened Word" for r in j.rows()))
    host.s.active = "What was I doing?"; check("but not the question itself", not any(r["id"] == "now" for r in j.rows()))
    with patch.object(privacy, "names", Fake(all=lambda: privacy.Names.UNREAD, hides=lambda *a: True, shut=lambda *a: True)):
        check("a private one is only called private", "cloud server" not in json.dumps(j.rows()) and "A private request" in json.dumps(j.rows()), j.rows())
    h.close(); return host


def buttons():
    host, h, j = filled("buttons"); at = lambda text: next((r for r in j.rows() if r["text"] == text), None); press = lambda do, text: j.clicked(dict(t="jobs", do=do, id=at(text)["id"]))
    team = host.addons["workers"]; told = []
    pricing = next(x for x in team.all if x.name == "pricing"); pricing.tell = told.append
    press("go", "Background agent pricing"); check("go on with an agent: it is told to go on, and what is done stays", len(told) == 1 and "Go on" in told[0], told)
    press("forget", "Background agent table"); check("forget an agent: off the list, and not back after a restart", not at("Background agent table") and not (workers.WORK / ".jobs/bb.json").exists() and at("Background agent pricing"))
    press("forget", "A message to docs thread"); file = json.loads((host.data / "agents_open.json").read_text("utf-8")); check("forget a message: it does not go out, the answer is still waited for", not at("A message to docs thread") and not file["kept"] and len(file["open"]) == 1, file)
    press("forget", "Watching for the render"); check("forget a watch", not at("Watching for the render") and not h.state["watchers"]); press("forget", "open my calendar"); check("forget a plan, and only that one", [x["id"] for x in h.state["schedules"]] == [6], h.state["schedules"])
    press("forget", "open the report, today at 9:00 AM"); check("forget what was missed", not h.state["missed"]); press("forget", "open the invoice"); check("out of the line", not host.s.jobs.queue)
    press("go", "Order the cloud server and submit it"); led = next(x for x in h.all_runs() if x.get("led")); check("go on with a long request: pilot.py gets that very one", until(lambda: host.did == ["go on with job " + course.identity(led)]), host.did)
    press("forget", "Order the cloud server and submit it"); check("forget it: the routine stays", not at("Order the cloud server and submit it") and at("Stream mode") and "cloud server" not in (host.data / "habits.json").read_text("utf-8"))
    host.did.clear(); press("go", "Stream mode"); check("go on with a routine: the step that is left, and no other", until(lambda: host.did == ["mute Discord"] and not h.running), host.did)
    host.pushed.clear(); j.clicked(dict(t="jobs", do="go", id="run/none")); check("one that is gone: it says so and does nothing", any(m.get("do") == "trouble" and "finished or gone" in m["text"] for m in host.pushed), host.pushed)
    r = dict(ask="open the diary", at=time.time() - 4000, why="closed", id=None, when="", harmless=True, so=None, do=lambda: told.append("diary"), entry=dict(request="open the diary")); h.late.rows = [r]
    check("late: it waits for him", at("open the diary")["state"] == "yours"); press("go", "open the diary"); check("  go on does it once", until(lambda: told[-1] == "diary") and not h.late.rows and told.count("diary") == 1, told)
    h.close()


def answers():
    """Two messages to the same private chat, even in the same clock tick, have separate waits."""
    import agents
    host = Host("answers"); j = host.addons["jobs"] = jobs.Jobs(host)
    path, since = host.data / "agents_open.json", time.time()
    chat = dict(app="codex", id="hidden-chat", title="Hidden title")
    saved = [dict(conv=chat, receipt=dict(text=text), since=since) for text in ("First request", "Second request")]
    path.write_text(json.dumps(dict(open=[dict(x, _wait_id="old") for x in saved])), "utf-8")

    def load():
        with patch.object(agents.parts, "stays", return_value=True):
            a = host.addons["agents"] = agents.Agents(host, App(), path)
        a.private = lambda *args: True
        return a

    def disk(): return json.loads(path.read_text("utf-8"))["open"]
    def ids(): return [r["id"] for r in j.rows() if r["id"].startswith("answer/")]
    def click(one):
        host.pushed.clear(); j.clicked(dict(t="jobs", do="forget", id=one))
        return next((m["text"] for m in host.pushed if m.get("do") == "trouble" and m["id"] == one), "")

    with patch.object(agents.Agents, "deliver") as sent:
        a = load(); text = say(host, "what was I doing?"); first, second = pointing.current(host).keys
        check("same chat and time: two separate private rows", first != second and ids() == [first, second]
              and "answer/old" not in ids() and text.count("one of your private chats") == 2
              and not any(s in text + json.dumps(host.pushed) for s in (chat["id"], chat["title"], "request", "codex")), text)
        a.was["open"].reverse()
        back = say(host, "forget the first one")
        check("the number still means the first saved wait after a reorder", "I do not wait" in back and ids() == [second]
              and disk() == saved[1:] and a.was["open"][0]["receipt"] == saved[1]["receipt"], back)
        check("a second forget cannot take its place", "finished or gone" in say(host, "forget the first one") and ids() == [second]
              and "Forgot" not in j.told(j.quick("forget the first one")))
        a.close(); a = load(); restored, = ids()
        check("a restart invalidates old buttons and numbers", restored != second and "finished or gone" in click(second)
              and "finished or gone" in say(host, "forget the second one") and ids() == [restored] and disk() == saved[1:])

        # Make real waits, holding the worker threads just before their first poll.
        a.hub.apps = {"codex": Fake()}; a.known = [dict(rows=[chat])]
        a.book = lambda *args, **kw: Fake(over=None, shut=True)
        with patch.object(threading.Thread, "start"):
            a.resume()
            a.follow(chat, saved[0]["receipt"], True, "", since=since)
            live, other = a.open.values(); one, two = ids()
            a.open = dict(reversed(list(a.open.items())))
            check("resuming preserves the row and a button affects only its live wait after a reorder",
                  one == restored and one != two and not click(two) and other["gone"].is_set() and not live["gone"].is_set()
                  and ids() == [one] and [x["receipt"] for x in disk()] == [saved[1]["receipt"]] and "_wait_id" not in disk()[0])
            say(host, "what was I doing?")
            let_go = a.let_go
            def finish(kind, key):
                live["turn"].over = time.time()  # completed after Jobs.press looked, before worker cleanup
                return let_go(kind, key)
            with patch.object(a, "let_go", finish):
                check("completion during a press cannot report success", "finished or gone" in say(host, "forget the first one")
                      and not live["gone"].is_set() and not ids())
            a.open.clear()
            a.follow(chat, saved[1]["receipt"], True, "", since=since)
            replacement, = a.open.values(); new, = ids()
            check("the same request again is safe from both stale choices", new != one and "finished or gone" in click(one)
                  and "finished or gone" in say(host, "forget the first one") and not replacement["gone"].is_set())
            a.follow(chat, saved[0]["receipt"], True, "", since=since)
            sibling = list(a.open.values())[-1]
            with patch.dict(sibling, _wait_id=replacement["_wait_id"]):
                check("an ambiguous id stops neither wait", "finished or gone" in click(new)
                      and not any(x["gone"].is_set() for x in a.open.values()))
            before = disk()
            with patch.object(agents.pc, "keep", side_effect=PermissionError):
                warning = click(new)
            check("a failed save warns that the wait might return", "after a restart" in warning and disk() == before
                  and replacement["gone"].is_set() and not sibling["gone"].is_set()
                  and any(m.get("t") == "note" and m["text"] == warning for m in host.pushed), warning)
        check("listing and forgetting waits sends nothing", not sent.called and not host.did)
        a.close()


def words_():
    host, h, j = filled("words"); own = lambda text: (host.__setattr__("said", text), j.quick(reflex.smooth(text) if getattr(j, "WHOLE", False) else reflex.plain(reflex.smooth(text)), None))[1]        # as host.py hands it over
    yes = ["What was I doing?", "What were we doing?", "so what was I doing again".replace(" again", ""), "What was I in the middle of?", "Show my jobs", "what jobs are open", "What did I have going?", "Okay, what was I doing before?", "Wait, what was I doing before the crash, can you remind me?", "So which of my jobs got interrupted when Windows restarted?", "Give me a quick status on all my stuff that's running or waiting."]
    no = ["What was I doing wrong in this formula?", "What was I doing on Tuesday", "Where was I?", "Show my jobs folder", "go on", "forget it", "What are you doing?", "what was he doing", "write what was I doing", "go on with the first chapter", "cancel the first meeting", "What was I doing in the spreadsheet when the numbers stopped adding up?", "Which programs are still running, my laptop is so slow", "How many print jobs are still waiting in the queue", "What's on my to do list for today",
          "Forget the second one I wrote in that email", "Go on with the first slide, the one with the bar chart", "Cancel the second order", "forget the first one and open the second one", "Don't forget the first one", "Skip the second song", "forget the third point in my presentation", "Take the second photo off the page", "The email to Dana, the second one, delete it", "Open the report, the second one", "The one about the server, don't touch it, the second one, open it", "Run the second test in the project", "Take off number four, not that one.", "Forget the second one, no, wait"]
    check("these ask for the list", all((own(t) or {}).get("act") == "list" for t in yes), [t for t in yes if not own(t)]); say(host, "what was I doing"); check("these do not", not any(map(own, no)), [(t, own(t)) for t in no if own(t)])
    ids = [r["id"] for r in j.rows()]; n = ids.index(next(r["id"] for r in j.rows() if r["text"].startswith("Watching")))
    check("a number is the one he was told", (own(f"forget number {n + 1}") or {}).get("id") == ids[n], ids); check("one that is not on the list is nobody's", own("forget number 29") is None)
    many = {"Um, yeah, can you start on number three please?": ("go", 3), "Okay, forget the second one, I already did that yesterday": ("forget", 2), "Um, the second one, market day, go ahead and resume it.": ("go", 2), "Oh, the fourth one, just remove that.": ("forget", 4), "Sure, pick up where you left off with item two": ("go", 2), "Take number three off the list please.": ("forget", 3), "Um, the thing about the server logs, the second one, can you continue that?": ("go", 2),
            "Hey, just run item two for me.": ("go", 2), "Ignore item one, I already handled it.": ("forget", 1), "Delete job number one, I'm not going to need it.": ("forget", 1), "Let's tackle the third one first.": ("go", 3), "I'll take number four.": ("go", 4), "Pull item two off the list, I'm done with it.": ("forget", 2), "Hey, just remove the second item from what you read, thanks.": ("forget", 2)}
    check("a place in the list, however he puts it", all((own(t) or {}).get("act") == a and own(t)["id"] == ids[k - 1] for t, (a, k) in many.items()), [(t, own(t)) for t in many])
    check("the planner hears that there are jobs, and not what they are", (tale := j.around()).startswith(f"What he gave you to do: {len(j.rows())} on") and not any(r["text"] in tale for r in j.rows()), tale)
    j.noted("open Notepad", dict(steps=[dict(do="open")])); check("after another request a bare number is no longer about the list", own("forget the second one") is None); say(host, "what was I doing")
    check("a request is gone on with where requests are", h.onward("go on with the first one") is True and own("go on with the first one")["id"] == ids[0]); check("  and a number of another part is not taken for one", h.onward(f"go on with the {['first', 'second', 'third', 'fourth', 'fifth', 'sixth', 'seventh', 'eighth'][n]} one") is False)
    check("a pending question gets first refusal", not h.onward("go on with the first one", other=True))
    check("quoted or half said, nothing happens", own(f"\u201cforget number {n + 1}\u201d") is None and own(f"forget number {n + 1}...") is None)
    with patch("time.monotonic", return_value=time.monotonic() + course.SOON + 1):
        check("ten minutes later a number means nothing", own(f"forget number {n + 1}") is None)
    for step in (dict(do="jobs", act="forget", id=ids[0]), dict(do="jobs", act="go", id=ids[0])):
        try: j.serve(step); out = "done"
        except Trouble as e: out = str(e)
        check(f"a model cannot {step['act']} one", "only he" in out and not host.did, out)
    host.by_phone = True; check("nor can his phone", own("what was I doing") is None); host.by_phone = False
    host.addons["steps"] = Fake(quick=lambda text, window: dict(do="steps", act="now")); check("in the middle of small steps the words are about those", own("What was I doing?")["do"] == "steps"); del host.addons["steps"]
    import tongue
    with patch.object(tongue, "code", "de"): check("in German", (own("Was habe ich gerade gemacht?") or {}).get("act") == "list")
    h.close()


def references():
    import host as hosting, system, windowing
    h = Host("references")
    h.s.terppilot = Fake(guest=None, open=False)
    h.s.pending = None
    h.s.from_phone = lambda: False
    h.s.log, h.s.push, h.s.approve, h.s.hands, h.s.desktop, h.s.data = h.log, h.push, h.approve, None, None, h.data
    host = hosting.Host(h.s)
    j = host.addons["jobs"] = jobs.Jobs(host)
    took = []
    rows = [dict(id=f"test/{n}", state="paused", text=name, why="", at="", when=10-n, can=["go", "forget"])
            for n, name in enumerate(("Red rocket", "Blue moon", "Red planet"))]
    j.add("test", lambda: rows, lambda act, key, row: took.append((act, key)))
    j.listed()
    pick = lambda text: host.quick(text, None) or {}
    last = pick("Go on with the last one")
    check("the last job means the one at the bottom", last.get("id") == "test/2", last)
    check("a part of its name", pick("Resume the moon job").get("id") == "test/1")
    for text in ("Resume the task in second place", "Continue the middle one of those three", "Go on with the middle one of the three jobs", "Resume the one with moon on it"):
        check(text, pick(text).get("id") == "test/1")
    for text in ('Resume the "Blue moon" job', "Continue the one marked in blue", "Resume the one in the middle of the list", "Pick up the one at position two"):
        check(text, pick(text).get("id") == "test/1")
    for text in ('"Resume" Blue moon', 'Forget "the second one"', 'The job says "Resume Blue moon"'):
        check("not an order: " + text, pick(text).get("do") != "jobs")
    for text in ("Continue the red job at the bottom", "Resume Red Planet, the final one", "Resume the red one, the third job", "Can you pick up the very last one on that list?"):
        check(text, pick(text).get("id") == "test/2")
    check("conflicting directions never resume either one", pick("Resume the first one, Blue moon").get("do") != "jobs")
    cards = []
    host.approve = lambda what, item: cards.append((what, item)) or False
    forget = pick("Forget the blue one")
    try: j.serve(forget)
    except Trouble: pass
    check("forget names just that job and respects no", len(cards) == 1 and "Blue moon" in str(cards) and not took, cards)
    def reused(what, item):
        rows[1]["text"] = "Other queued job"
        return True
    host.approve = reused
    try: j.serve(forget)
    except Trouble: pass
    check("a recycled queue ID doesn't get the yes for Blue moon", not took, took)
    rows[1]["text"] = "Blue moon"
    took.clear()
    for text in ("The planet, continue that", "Resume the one with the planet in it", "Resume the one that's called Red Planet"):
        check(text, pick(text).get("id") == "test/2")
    ask = pick("Resume the red one")
    check("both names, no action", ask.get("do") == "ask" and all(x in ask["say"] for x in ("Red rocket", "Red planet")) and not took, ask)
    if ask.get("do") == "ask":
        ask.present(host)
        host.noted("Resume the red one", dict(status="ask", say=ask["say"], steps=[]))
        check("second of those two, not second of the list", pick("the second one").get("id") == "test/2")
    j.listed()
    for bad in ("yes", "don't resume the last one", "resume the last one and delete it", "say resume the last one", "press the second button"):
        check("no job action for " + bad, pick(bad).get("do") != "jobs")
    j.listed()
    h.s.terppilot.open = True
    check("a question from another part owns the ordinal", not pick("go on with number two"))
    h.s.terppilot.open = False
    h.s.pending = {"what": "Allow?"}
    check("a card owns the answer", not pick("go on with the second one"))
    h.s.pending = None
    check("only the list just shown owns a number", not pick("yes"))
    choice = pick("go on with the first one")
    rows.pop(0)
    try: j.serve(choice)
    except Trouble: pass
    check("gone is not the new first job", not took)
    j.listed()
    files = host.addons["system"] = system.System.__new__(system.System)
    files.host, files.files, files.layouts, files.kept = host, Fake(places={}), [], dict(done=[], layouts={})
    paths = [str(h.data / f"{x}.txt") for x in ("Azure", "Crimson")]
    for p in paths: Path(p).write_text("first", encoding="utf-8")
    files.found, files.every, files.fresh = paths, paths, time.time()
    files.open = lambda p, app=None: took.append(p)
    for title in ("Open the second one, Crimson", "Open Crimson, the one at the bottom", "Open the file with Crimson in its name"):
        check(title, pick(title).get("n") == 2)
    check("same-kind list named explicitly", pick("open the second one from the file list").get("n") == 2)
    check("the right list could be a different list", pick("open the second one from the right list").get("do") != "sys")
    check("a different kind of list isn't the file list", pick("open the second one from the link list").get("do") != "sys")
    check("an ambiguous it names both instead of picking the first", pick("open it").get("do") == "ask")
    ask = pick("that one")
    check("that without a focus asks by name", ask.get("do") == "ask" and "Azure" in ask["say"] and "Crimson" in ask["say"])
    step = pick("open the last one")
    check("the newer file list wins", step.get("do") == "sys" and step.get("n") == 2, step)
    if step.get("do") == "sys":
        files.serve(step, None)
        check("it means the file just opened", pick("open it").get("n") == 2)
        check("the other means its sibling", pick("open the other one").get("n") == 1)
        check("same action by name", pick("same thing for Azure").get("n") == 1)
        for text in ("Open the file at the top of your list", "Open the very first one in there", "Open the file listed first", "Open it up"):
            check(text, pick(text).get("n") == (2 if text == "Open it up" else 1))
        for text in ("Azure please", "How about Azure?", "Azure too?", "Same for the one labelled 'Azure'", "Do that again but for Azure", "The same thing this time with Azure", "And now for Azure"):
            check(text, pick(text).get("n") == 1)
        host.addons["pickers"] = Fake(ready=lambda window, act: act == "file")
        check("choosing it in a file dialog means the current file", pick("choose it") == dict(do="pick", act="file", n=2))
        del host.addons["pickers"]
        check("a question about a filename isn't an order", not pick("Azure?"))
        for text in ("Now do Azure too", "Do the same thing with the Azure one", "And Azure as well", "Do it for the one named Azure", "Let's open up the other file"):
            check(text, pick(text).get("n") == 1)
        check("an ordinal digit", pick("2").get("n") == 2)
        for text in ("Open the one you just did", "Open the same one as before", "The Crimson file, go ahead and open that"):
            check(text, pick(text).get("n") == 2)
        check("the label isn't an order", not pick("The Crimson file says open that").get("do"))
        def changed(what, item):
            cards.append((what, item))
            files.found = paths[::-1]
            return True
        host.approve = changed
        with patch.object(system, "bin_takes"), patch.object(system, "recycle", lambda *a, **k: took.append("delete")):
            try: files.serve(pick("delete the other one"), None)
            except Trouble: pass
        check("the delete card names Azure and a newer list cancels its yes", "Azure.txt" in cards[-1][0] and "delete" not in took, cards)
        files.found = paths
        first = pick("open the first file")
        files.found = paths[::-1]
        try: files.serve(first, None)
        except Trouble: pass
        check("a replacement list cancels even an already understood step", took == [paths[1]])
        files.found = paths
        repeat = pick("open the second one")
        Path(paths[1]).rename(paths[1] + ".old")
        Path(paths[1]).write_text("different", encoding="utf-8")
        try: files.serve(repeat, None)
        except Trouble: pass
        check("a replacement even under the same name is not it", took == [paths[1]], took)
    w = host.addons["windowing"] = windowing.Windowing(host)
    windows = [dict(window_id=17+i, pid=i, title=name, minimized=False) for i, name in enumerate(("Atlas", "Ocean"))]
    host.desktop, w.name, w.show = Fake(windows=lambda: windows), lambda x: x["title"], lambda x: took.append(x["title"])
    w.do_list({}, None)
    for text in ("Can you bring the last window to the front?", "Switch me over to number two", "Focus on the bottom one", "Go to the latter of the two"):
        check(text, pick(text).get("n") == 2)
    step = pick("go to the last one")
    check("a newer window list wins", step.get("do") == "windowing" and step.get("n") == 2, step)
    if step.get("do") == "windowing":
        windows[-1]["pid"] += 12
        try: w.serve(step, None)
        except Trouble: pass
        check("a recycled window handle doesn't get the action", "Ocean" not in took)
    check("the older file reference is not back after the failed window action", not pick("open the Azure file").get("do"))
    front = Fake(at=dict(window_id=17))
    w.do_list({}, front)
    for text in ("The second one please", "Now the other one", "Take me back to the other one", "Bring the other window up"):
        check(text, (host.quick(text, front) or {}).get("n") == 2)
    with patch("time.monotonic", return_value=time.monotonic() + 601), patch("time.time", return_value=time.time() + 601):
        check("a stale list is not used", pick("go to the last one").get("do") != "windowing")


def named():
    import host as hosting, small, system
    h = Host("named")
    h.s.terppilot = Fake(guest=None, open=False)
    h.s.pending, h.s.from_phone = None, lambda: False
    h.s.log, h.s.push, h.s.approve, h.s.hands, h.s.desktop, h.s.data = h.log, h.push, h.approve, None, None, h.data
    host = hosting.Host(h.s)
    files = host.addons["system"] = system.System.__new__(system.System)
    files.host, files.files, files.layouts, files.fresh = host, Fake(places={}), [], time.time()
    took = []
    files.open = lambda p, app=None: took.append(p)
    pick = lambda text: host.quick(text, None) or {}
    reports = [str(h.data / f"Build Notes {x}.txt") for x in ("Archive", "Work")]
    for p in reports: Path(p).write_text("notes", encoding="utf-8")
    files.found = reports
    check("two alike without a recent open are still a question", pick("open the build notes file again").get("do") == "ask")
    files.serve(pick("open the second file"), None)
    for text in ("Reopen the Build Notes file", "Bring back the Build Notes I was just reading", "Open the Build Notes again, the same one as before",
                 "Pull up the second file please, Build Notes Work"):
        check(text, pick(text).get("n") == 2, pick(text))
    check("say which copy was opened", "Work" in files.told(dict(act="file", how="open", n=2)))
    for text in ("Reopen the release notes", "Reopen the Build Notes and publish", "Reopen the Build Notes for Ada", "Don't reopen the Build Notes"):
        check(text, pick(text).get("do") != "sys")
    check("the other file is still available", pick("open the other one").get("n") == 1)
    with patch.object(files, "open", return_value=Outcome("unsure", "No window appeared.")):
        check("an unconfirmed open isn't done", not files.serve(pick("open the other one"), None).done)
    check("an unconfirmed open can't take over focus", pick("reopen the build notes").get("n") == 2)
    for text in ("Open the Atlas Grid file and push it", "Find the Atlas Grid file", "Open the file in that folder", "Open the last file",
                 "Open the file where the timeout constant is defined", "Open the last one I recorded so I can review the file", "Open the rig file"):
        check("not a named open: " + text, not files.named_request(text))
    files.found = []
    matches = []
    for folder in ("Work", "Archive"):
        root = h.data / folder
        root.mkdir()
        path = root / "Atlas Grid.txt"
        path.write_text("notes", encoding="utf-8")
        matches.append((str(path), 5, time.time()))
    files.files.find = lambda *a, **kw: (matches, len(matches), [])
    goal = h.s.terppilot.goal = "Open the Atlas Grid text file"
    step = pick(goal)
    check("a missing path can be looked up", step.get("act") == "find", step)
    if step.get("act") == "find":
        took.clear()
        try: files.serve(step, None)
        except small.Which as e: check("a real tie names both folders", "Work" in str(e) and "Archive" in str(e))
        else: check("two equal matches must ask", False)
        check("neither is opened", not took)
        window = Fake(app="explorer.exe", at=dict(window_id=53))
        host.desktop = Fake(current=lambda: Fake(at=dict(window_id=53)))
        with patch.object(system.carry, "shows", return_value=(h.data / "Archive", [])):
            reply = files.serve(step, window)
        check("one copy is in front; name it and keep the other", took == [matches[1][0]] and "Archive" in reply and "other one" in reply, reply)
        took.clear()
        matches.pop()
        reply = files.serve(step, None)
        check("one exact match, named aloud", took == [matches[0][0]] and "Atlas Grid" in reply, reply)


def broken():
    host, h, j = filled("broken"); host.addons["agents"].lock = None; text = say(host, "what was I doing?")
    check("one part that cannot be read costs its rows, and he hears that", "Order the cloud server" in text and "could not look everywhere" in text and not any(r["id"].startswith("answer") for r in j.rows()), text)
    pressed = []; j.add("engine", lambda: [dict(id="engine/7", state="cut", text="Pay the invoices", why="The PC went off", at="row 40 of 120", when=time.time(), can=["go"])], lambda act, key, row: pressed.append((act, key)) or "It goes on at row 40")
    row = next(r for r in j.rows() if r["id"] == "engine/7"); back = j.press("go", "engine/7"); check("one more store is one line of code: its rows are in the list, and it does the rest itself", row["state"] == "cut" and pressed == [("go", "7")] and back == "It goes on at row 40", (row, back))
    def dead(): raise OSError("held")
    j.add("dead", dead, None); check("  and one that breaks takes nothing with it", any(r["id"] == "engine/7" for r in j.rows()) and "dead" in j.missing)
    empty, h2, j2 = begin("empty"); check("nothing open is said", say(empty, "what was I doing?") == "Nothing is open: no job runs, waits or stopped."); h.close(); h2.close()


if __name__ == "__main__":
    if sys.argv[1:2] == ["program"]: program(*sys.argv[3:5]); sys.exit()
    HOME.mkdir(parents=True); workers.WORK = HOME / "nowhere"; ALL = dict(killed=killed, rows=rows, buttons=buttons, answers=answers, words=words_, broken=broken, references=references, named=named)
    for part in sys.argv[1:] or ALL:
        workers.WORK = HOME / part / "work"; ALL[part]()
    shutil.rmtree(HOME, ignore_errors=True); print(f"{len(failed)} failed"); sys.stdout.flush(); os._exit(bool(failed))
