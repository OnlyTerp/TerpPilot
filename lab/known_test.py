"""Does it know him after a week? What he said and did, a new start, and then 25 sentences that need it: lab/known_week.json. No window, no model.

    python lab/known_test.py [n]        n: only that sentence
"""
from here import LAB, ROOT, SCRATCH
import json, re, shutil, sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import desktop, habits, host as hosts, memory, notices, pc, pilot, sent, system
HOME = Path(SCRATCH + "/known-test"); shutil.rmtree(HOME, ignore_errors=True); HOME.mkdir(parents=True)
WEEK = json.loads(Path(LAB, "known_week.json").read_text("utf-8"))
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
    def __init__(self, life): self.apps, self.front, self.seen, self.only, self.life = {x: {} for x in APPS}, 1, {}, set(), life
    def windows(self, age=2): return []
    def titled(self, name): return None
    def elsewhere(self, pick, here=None): return None
    def current(self): return self.life.page
    def describe(self, window=None): return ""
    def bind_app(self, name): return name
    def open(self, name, target=None): self.life.opened.append(name); return window(title=name, n=50)
    def go(self, url, stay=True, current=None): self.life.went.append((url, getattr(url, "browser", "") or self.his_browser(url, bool(getattr(current, "url", ""))) or "")); return window(url, "It", 51)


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
        sent.BOOK.veiled.update({1: False, 50: False, 51: False}); self.page, self.ago, self.data = window(), 0, Path(data); self.clear(); (self.data / "calls").mkdir(parents=True, exist_ok=True)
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
        if self.l.brain.asked: r = dict(r, status="done", calls=1)         # what a real one would have done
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
    told, wrong = re.sub(r"(?m)^Recent talk: .*$", "", "\n".join(life.l.brain.asked)), []; say = str(r.get("say"))
    # without "Recent talk": that is what was said a moment ago, and not what it knows
    def need(ok, what): ok or wrong.append(what)
    names = lambda w, text: re.search(rf"(?i)\b{re.escape(w)}\b", text)
    if "goes" in x: need([(u.rstrip("/"), b.casefold()) for u, b in life.went] == [(x["goes"].rstrip("/"), x["in"].casefold())], "goes")
    if "brain" in x: need(told and all(names(w, told) for w in x["brain"]), "brain")
    if "asks" in x: need(say.endswith("?") and x["asks"] in say and not told, "asks")
    if "runs" in x: need(life.ran == x["runs"], "runs")
    if "layout" in x: need(life.laid == [x["layout"]], "layout")
    if "says" in x: need(x["says"] in say, "says")
    if "forgot" in x: need(not life.went and x["forgot"] not in " ".join(life.host.addons["memory"].notes.all()), "forgot")
    if "never" in x: need(not any(names(w, told + str(life.ran)) for w in ([x["never"]] if isinstance(x["never"], str) else x["never"])), "never")
    life.close(); return wrong, (say, life.went, life.opened, life.ran, life.laid, told[-500:])


COIN = "https://pump.fun/coin/%sgDB8fe6KNjn2MYtkzZcRjQy3t9GHdC8uHYmW2hr"


def fresh(name, *notes):
    life = Life(HOME / name); life.host.addons["memory"].notes.save(list(notes)); return life


KEYS = {"a password reset": "token=Zk3n8", "a sign-in return": "code=4%2F0AX4&scope=email", "its state": "state=af0ifjs", "an API key": "key=AbC", "a share link": "rlkey=x1y2", "a signature": "sig=9f8e", "auth": "auth=1a2b", "a login": "oauth_verifier=9k2", "a session": "sessionId=77ab",
        "a password": "password=hunter", "a ticket": "ticket=ST-1-ab", "a signed file": "X-Amz-Signature=ab12&X-Amz-Expires=900", "an invitation": "invite=q7", "a reset code": "oobCode=q7", "a name nobody knows": "h=Zk3n8Qp2Lm9Xv4Tr7Bw1", "no name at all": "Zk3n8Qp2Lm9Xv4Tr7Bw1",
        "one inside another": "next=https%3A%2F%2Fa.com%2Fx%3Ftoken%3DZk3n8"}
STAYS = ("https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=PLrAXtmErZgOeiKm4sgNOknGvNjby9efdf", "https://www.tradingview.com/chart/?symbol=BINANCE%3ASOLUSDT", "https://a.com/s?keyword=lamps&author=ann&authuser=0", "https://jup.ag/swap?outputMint=7GCihgDB8fe6KNjn2MYtkzZcRjQy3t9GHdC8uHYmW2hr",
         "https://a.com/reset-button-guide/how-to-press", COIN % "AAA1")


def keys():
    """An address that lets in whoever has it is not written down."""
    def both(name, url):
        a = fresh(name); a.page = window(url, "A page"); a.says("what is this"); r = a.says("remember this page as my hideout"); a.close()
        return [json.loads(x)["url"] for p in (a.data / "calls").glob("*") for x in p.read_text("utf-8").splitlines() if json.loads(x)["kind"] == "page"], a.host.addons["memory"].notes.all(), r
    for n, (what, query) in enumerate(KEYS.items()):
        logged, noted, r = both(f"key{n}", "https://a.com/x?page=2&" + query); check(f"{what}: logged without it, not noted, and he is told", set(logged) == {"https://a.com/x"} and not noted and "holds a key" in r["say"], (logged, noted, r["say"]))
    for n, url in enumerate(("https://a.com/gh" + "p_abcdefghijklmnopqrst12345/x", "https://a.com/reset-password/Zk3n8Qp2Lm9X", "https://hooks.slack" + ".com/services/T0001/B0001/abcdefgh1234")):
        logged, noted, r = both(f"path{n}", url); check(f"a key in the path: nothing is kept of {url[:30]}", not logged and not noted and "holds a key" in r["say"], (logged, noted, r["say"]))
    for n, url in enumerate(STAYS): logged, noted, _ = both(f"stays{n}", url); check(f"stays whole: {url[:60]}", set(logged) == {url} and noted == [f"My hideout is {url}"], (logged, noted))
    logged, noted, _ = both("noise", "https://a.com/x?id=5&gclid=Zk3n8Qp2Lm9Xv4Tr7Bw1&utm_source=b"); check("what only counts visitors goes, the page stays", set(logged) == {"https://a.com/x?id=5"} and noted == ["My hideout is https://a.com/x?id=5"], (logged, noted))


def edges():
    """What must not happen, and what he is asked."""
    notes_of = lambda life: life.host.addons["memory"].notes.all()
    a = fresh("private"); a.page = window(COIN % "PRIV", "Secret coin"); sent.BOOK.veiled[1] = True
    a.ago = 1; a.says("how old is this coin"); a.says("remember this page as my vault page two"); a.says("remember this page as my hideout"); a.ago = 0
    logged = "".join(p.read_text("utf-8") for p in (a.data / "calls").glob("*")); check("a private window leaves no page and no note", "pump.fun" not in logged and not notes_of(a), (logged, notes_of(a)))
    sent.BOOK.veiled[1] = False; a.s.hush = True; a.ago = 1; a.says("how old is this coin"); check("nor does a request that is kept out of the logs", "pump.fun" not in "".join(p.read_text("utf-8") for p in (a.data / "calls").glob("*")))
    a = fresh("three")
    for n, name in enumerate(("Bonkler", "Moodeng", "Popcat")): a.ago, a.page = 1, window(COIN % f"AAA{n}", f"{name} (X) - pump.fun"); a.says("how old is this coin")
    a = Life(HOME / "three"); a.says("the coin from this morning"); check("none this morning: nothing is opened in its place", not a.went, a.went)
    r = a.says("the coin from yesterday"); check("three coins: he is asked which, the last one first", r["say"] == "Which one: Popcat (X), Moodeng (X) or Bonkler (X)?" and not a.went, r)
    a.says("Moodeng"); check("and his answer opens it", [u for u, _ in a.went] == [COIN % "AAA1"], a.went)
    for said in ("the news from yesterday", "the meeting from yesterday", "what did I miss yesterday", "the file I downloaded yesterday"): a.clear(); a.says(said); check(f"no page of his: {said}", not a.went, a.went)
    for n, (said, url, other) in enumerate((("the pull request from yesterday", "https://github.com/a/game/pull/41", "https://github.com/a/game/issues/7"), ("open the PR from yesterday", "https://github.com/a/game/pull/41/files", "https://github.com/a/game"), ("go back to the issue I was looking at yesterday", "https://github.com/a/game/issues/7", "https://github.com/a/game/pull/41"),
                                            ("the ticket from yesterday", "https://linear.app/acme/issue/GAM-12/jump-feels-late", "https://linear.app/acme/inbox"), ("show me the repo from yesterday", "https://github.com/a/game", "https://github.com/notifications"), ("the sheet from yesterday", "https://docs.google.com/spreadsheets/d/1AbC/edit", "https://docs.google.com/document/d/1AbC/edit"))):
        a = fresh(f"work{n}"); a.ago = 1
        for u in (url, other): a.page = window(u, "Something"); a.says("what is this")
        a.ago, a.page = 0, window(); a = Life(a.data); a.says(said); check(f"at work: {said}", [u for u, _ in a.went] == [url], a.went)
    a = fresh("trello", "My board is on Trello"); a.says("open my board"); check("open my board, and Trello is no app here", a.went or a.opened, (a.went, a.opened, a.l.brain.asked[:1]))
    a = fresh("kim"); a.says("message Kim happy birthday"); a.says("never mind"); r = a.says("message Kim happy birthday"); check("asked once and no more", r["status"] == "done" and a.l.brain.asked, r)
    check("nothing is noted without an answer", not notes_of(a), notes_of(a))
    a = fresh("kim2"); a.says("text my mom that I am late"); a.says("on WhatsApp please"); check("the request goes on by itself with his answer in it", "text my mom on WhatsApp that I am late" in "\n".join(a.l.brain.asked) and notes_of(a) == ["My mom is on WhatsApp"], (a.l.brain.asked[:1], notes_of(a)))
    for said in ("message Claude to run the tests", "text him that I am late", "message Hermes hello", "write to Sam's document", "message board"): a = fresh("not" + said[-5:]); r = a.says(said); check(f"nobody to be asked about: {said}", "In which app" not in str(r["say"]), r)
    a = fresh("mail"); r = a.says("write to my daughter at anna@example.com that I sorted it"); check("a mail address is where", "In which app" not in str(r["say"]), r)
    a = Life(HOME / "three"); a.l.guest = Fake(now=None); check("another program is told nothing of his days", not a.host.quick("the coin from yesterday", a.page))
    a = fresh("inchat"); a.page = window("https://discord.com/channels/1", "Kim - Discord"); r = a.says("message Kim hello"); check("in a chat he is not asked", "In which app" not in str(r["say"]), r)
    a = fresh("usual"); a.says("the usual"); a.says("what is the weather in Lisbon"); check("a question is nobody's usual", not a.host.addons["habits"].names, a.host.addons["habits"].names)
    a = fresh("once"); a.page = window("https://x.com/home", "X"); a.says("no, in Chrome"); check("in Chrome this time: opened there, and nothing noted", a.went == [("https://x.com/home", "Chrome")] and not notes_of(a), (a.went, notes_of(a)))
    a = fresh("chart", "My charts are on dexscreener.com/solana"); a.page = window("https://x.com/home", "X"); a.page.rows[2] = dict(role="Hyperlink", label="Charts", selected=False, enabled=True, id=2); a.page.body = [dict(r, id=i) for i, r in a.page.rows.items()]
    a.says("open the charts"); got = list(a.went); a.clear(); a.says("open my charts"); check("the charts can be on the page in front, my charts are his", not got and [u for u, _ in a.went] == ["https://dexscreener.com/solana"], (got, a.went))
    a = fresh("undo", "Sam is on Telegram"); a.says("Sam is on Discord now"); had = notes_of(a); a.says("undo that"); check("undo brings the old note back", had == ["Sam is on Discord"] and notes_of(a) == ["Sam is on Telegram"], (had, notes_of(a)))
    a = fresh("named", "Sam is on Telegram"); a.says("Hey Terp, Sam is on Discord now"); check("his name for it is no part of the note", notes_of(a) == ["Sam is on Discord"], notes_of(a))
    for n, said in enumerate(("Hey TerpPilot, remember this page as my bug list", "Um, remember this page as my bug list.", "Erm, remember this page as my bug list", "Can you remember this page as my bug list?", "Remember this page as my bug list, thanks.")):
        a = fresh(f"called{n}"); a.page = window("https://a.com/bugs", "Bugs"); a.says(said); check(f"the page has the name he gave it: {said}", notes_of(a) == ["My bug list is https://a.com/bugs"], notes_of(a))
    for n, said in enumerate(("Hey TerpPilot, message Kim happy birthday", "Um, message Kim happy birthday")): a = fresh(f"asks{n}"); r = a.says(said); check(f"asked where: {said}", r["say"] == "In which app do you write to Kim?", r)
    a = fresh("always"); a.page = window("https://x.com/home", "X"); a.says("Um, always in Brave"); check("um, always in Brave", notes_of(a) == ["I always open web pages in Brave"], notes_of(a))
    a = fresh("rules")
    m = a.host.addons["memory"]; m.meant = [dict(said="show me coins", then="no, always by age", at=1)] + [dict(said=f"open thing {i}", then=f"no, the {i} other", at=2) for i in range(99)]
    m.last = dict(goal="sort the list", at=time.time(), way=None, name="", place=""); m.means(m.last, "no, by name"); check("a rule for good stays when the list is full", len(m.meant) == 100 and m.meant[0]["said"] == "show me coins" and m.meant[1]["said"] == "open thing 1", m.meant[:2])


if __name__ == "__main__":
    week(); only = int(sys.argv[1]) if sys.argv[1:] else 0
    print("notes after the week:", pc.Notes(HOME / "week" / "memory.md").all())
    for x in WEEK["then"]:
        if only in (0, x["n"]): wrong, seen = judge(x); check(f"{x['n']}: {x['say']}", not wrong, (wrong, seen))
    only or (edges(), keys())
    print(f"{good}/{good + bad}", flush=True); __import__("os")._exit(bad > 0)
