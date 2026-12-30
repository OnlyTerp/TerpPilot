"""Does it know him after a week? What he said and did, a new start, and then 25 sentences that need it: lab/everyday/known_week.json. No window, no model.

    python lab/known_test.py [n]        n: only that sentence
"""
from here import LAB, ROOT, SCRATCH
import json, shutil, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import desktop, habits, host as hosts, memory, notices, pc, pilot, sent, system
HOME = Path(SCRATCH + "/known-test"); shutil.rmtree(HOME, ignore_errors=True); HOME.mkdir(parents=True)
WEEK = json.loads(Path(LAB, "everyday", "known_week.json").read_text("utf-8"))
APPS = "discord, obs studio, brave, google chrome, firefox, spotify, telegram, whatsapp, premiere pro, notepad".split(", ")
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:700]}", flush=True)


def window(url="", title="Untitled - Notepad", n=1):
    w = Fake(at=dict(window_id=n, pid=1), rows={1: dict(role="Button", label="Save", selected=False, enabled=True)}, text="Save", title=title, app="chrome.exe" if url else "notepad.exe", options={}, blind=False, snapshot=1, holds=lambda c: False, url=url)
    w.describe = lambda: f"Window: {title}"; w.read = lambda: w; return w


class Desk(desktop.Desktop):
    """The real one, as far as it says what a name can mean. Nothing really opens."""
    def __init__(self, life): self.apps, self.front, self.seen, self.life = {x: {} for x in APPS}, 1, {}, life
    def windows(self, age=2): return []
    def titled(self, name): return None
    def elsewhere(self, pick, here=None): return None
    def current(self): return self.life.page
    def describe(self, window=None): return ""
    def bind_app(self, name): return name
    def open(self, name, target=None): self.life.opened.append(name); return window(title=name, n=50)
    def go(self, url, stay=True, current=None, browser=None): self.life.went.append((url, browser or getattr(self, "his_browser", lambda url: "")(url) or "")); return window(url, "It", 51)


class Brain:
    long, name, short, slow, asking, dropped = 10 ** 9, "b", False, False, False, False
    def __init__(self): self.asked = []
    def ask(self, text, on_text=None, picture=None): self.asked.append(text); on_text('{"do":"done","say":"Done."}\n'); return dict(final="", text="")
    def drop(self): return True
    def gone(self): return False


class Watch(habits.Habits):
    def loop(self): pass


class Life:
    """The program on one data folder. A new one on the same folder is a new start."""
    def __init__(self, data):
        self.page, self.ago, self.data = window(), 0, Path(data); self.clear(); (self.data / "calls").mkdir(parents=True, exist_ok=True)
        l = self.l = pilot.TerpPilot(Fake(call=lambda *a, **k: dict(ok=True, data={}, image=None)), Brain(), self.approve)
        s = self.s = Fake(push=lambda **k: self.pushed.append(k), log=self.log, approve=self.approve, hands=None, data=self.data, terppilot=l, hush=False, voice=Fake(know=lambda t: None), job=(1, "", [], None), errand=self.errand, state="off", speak=lambda *a, **k: None, asked=(0, 0),
                              timers=None, bell=lambda kind: None)
        s.desktop = self.desk = Desk(self); s.notes = pc.Notes(self.data / "memory.md"); h = self.host = l.host = hosts.Host(s)
        quiet = Fake(now=("", 0), past=[], close=lambda: None)
        sys_ = system.System(h, quiet, Fake(), Fake(), dict(desktop=[]), wait=0, display=Fake()); sys_.windows = lambda: []
        sys_.keep_layout = lambda had, name: sys_.change_layout(had or name, [dict(app="premiere pro", title="", full=False, n=0, main=True, screen=[0, 0, 1, 1], box=[0, 0, 1, 1])])
        sys_.do_layout = (lambda real: lambda step, w: self.laid.append(sys_.called(step["name"]) or step["name"]) if step.get("to") == "use" else real(step, w))(sys_.do_layout)
        h.addons.update(system=sys_, habits=Watch(h)); m = h.addons["memory"] = l.memory = memory.Memory(h); h.addons["notices"] = notices.Notices(h)
        if "before" in hosts.ADDONS: import before; h.addons["before"] = before.Before(h)
        l.services.update(remember=m.serve, forget=m.serve)
        h.addons["habits"].begin = lambda name, what="", only=None: self.ran.extend(h.addons["habits"].steps(name))
        l.emit = self.emit
    def clear(self): self.went, self.opened, self.laid, self.ran, self.cards, self.pushed, self.later = [], [], [], [], [], [], []
    def approve(self, what, item="", who="", many=()): self.cards.append((what, item or list(many))); return True
    def errand(self, text, wait=0, window=None, **more): self.later.append(text); return dict(status="done")
    def emit(self, kind, **f): pass
    def log(self, kind, **f):
        at = time.time() - self.ago * 86400
        with open(self.data / "calls" / f"{time.strftime('%Y-%m-%d', time.localtime(at))}_typed.jsonl", "a", encoding="utf-8") as out: out.write(json.dumps(dict(at=at, kind=kind, **f), ensure_ascii=False, default=str) + "\n")
    def says(self, text, steps=()):
        """One request, from his words to the end of it, as app.py goes about it."""
        self.l.brain.asked.clear(); self.host.seen.clear(); talk = self.talk = [*getattr(self, "talk", ())][-6:]
        r = self.l.run(text, self.page, 6, self.desk, talk=talk) or {}
        for x in steps: self.log("step", text=x, ok=True, ms=1)
        self.log("result", status=r.get("status"), say=str(r.get("say")), ms=5, calls=1); self.log("trace", goal=text[:80], way="brain", acted=1, **(dict(whole=text) if len(text) > 80 else {}))
        self.host.noted(text, r); self.talk = [*talk, f"user: {text}", f"assistant: {r.get('say')}"]; later, self.later = self.later, []
        for x in later: r = self.says(x)
        return r
    def close(self): self.host.addons["memory"].close(); self.host.addons["notices"].close(); time.sleep(.05)


def week():
    life = Life(HOME / "week")
    for x in WEEK["week"]:
        url, title = x.get("page") or ("", "Untitled - Notepad"); life.page, life.ago = window(url, title), x["day"]; life.says(x["say"], x.get("steps", ())); time.sleep(.02)
    life.close(); return life


def judge(x):
    """This sentence after a new start on a copy of that week."""
    data = HOME / f"s{x['n']}"; shutil.copytree(HOME / "week", data); life, all_ = Life(data), x["say"] if isinstance(x["say"], list) else [x["say"]]
    if x.get("after"): life.says(x["after"])
    for t in all_: life.clear(); r = life.says(t)
    told, wrong = "\n".join(life.l.brain.asked), []; say = str(r.get("say"))
    def need(ok, what): ok or wrong.append(what)
    if "goes" in x: need([(u.rstrip("/"), b) for u, b in life.went] == [(x["goes"].rstrip("/"), x["in"])], "goes")
    if "brain" in x: need(told and all(w.casefold() in told.casefold() for w in x["brain"]), "brain")
    if "asks" in x: need(say.endswith("?") and x["asks"] in say and not told, "asks")
    if "runs" in x: need(life.ran == x["runs"], "runs")
    if "layout" in x: need(life.laid == [x["layout"]], "layout")
    if "says" in x: need(x["says"] in say, "says")
    if "forgot" in x: need(not life.went and x["forgot"] not in " ".join(life.host.addons["memory"].notes.all()), "forgot")
    if "never" in x: need(not any(w.casefold() in (told + str(life.ran)).casefold() for w in ([x["never"]] if isinstance(x["never"], str) else x["never"])), "never")
    life.close(); return wrong, (say, life.went, life.opened, life.ran, life.laid, told[-500:])


if __name__ == "__main__":
    week(); only = int(sys.argv[1]) if sys.argv[1:] else 0
    print("notes after the week:", pc.Notes(HOME / "week" / "memory.md").all())
    for x in WEEK["then"]:
        if only in (0, x["n"]): wrong, seen = judge(x); check(f"{x['n']}: {x['say']}", not wrong, (wrong, seen))
    print(f"{good}/{good + bad}", flush=True); __import__("os")._exit(bad > 0)
