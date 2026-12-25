"""What stands between the last word and the first step: how a window is told, and when an answer counts as over. Stand-ins only: no window, no model.

    python lab/planner_test.py
"""
import io
import json
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import brain, pilot
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True)


# ---- the window -------------------------------------------------------------
def window():
    w = pilot.Window(None, 1, 1); w.title, w.options, w.snapshot = "Order Desk", {3: ["Low", "High"]}, "s"
    row = lambda role, label, **k: dict(role=role, label=label, enabled=True, **k)
    w.rows = {0: row("ListItem", "Maya - Lamp x2", selected=True), 1: row("Edit", "Customer", value="Maya"), 2: row("Edit", "Password", value="hunter2", is_password=True), 3: row("ComboBox", "Priority"),
              4: row("Button", "Open", parent_index=3), 5: row("Button", "Open"), 6: row("Button", "Close"), 7: row("Button", "Delete order"),
              8: row("TitleBar", "Order Desk", value="Order Desk"), 9: row("MenuItem", "System", parent_index=8), 10: row("Button", "Minimize", parent_index=8), 11: row("Button", "Close", parent_index=8),
              12: row("Edit", "Search orders", parent_index=8), 13: row("Button", "Clear priority", parent_index=3)}
    w.labels = ["Ready", "Customer", "Password", "Priority"]
    w.read = lambda: (setattr(w, "text", "\n".join([f"{r['label']}\n{r.get('value') or ''}" for r in w.rows.values()] + w.labels)), w)[1]
    return w.read()


w = window(); told = w.describe(); rows = {r["id"]: r for r in map(json.loads, (x for x in told.split("\n") if x.startswith("{")))}
check("the title bar, its buttons and the arrow of a drop-down are not told", not {4, 8, 9, 10, 11} & set(rows), told)
check("buttons of the same name that belong to the app are", rows[5]["name"] == "Open" and rows[6]["name"] == "Close", told)
check("what the app itself put into the title bar or a drop-down is told", {12, 13} <= set(rows), told)
check("what is left out can still be found by its number", 11 in w.rows)
check("a field's name is said once, on the field, and the rest of the text stays", 'Other text: ["Ready", "Password"]' in told, told)
check("a password is never told", "hunter2" not in told, told)


def asked(meanwhile):
    """He is asked about a delete, and something happens before he says yes. Was it done?"""
    w, done = window(), []
    def approve(what, chosen): meanwhile(w); return True
    l = pilot.TerpPilot(Fake(call=lambda *a, **k: done.append(a[0]) or dict(ok=True, ms=1, text="", data={})), Fake(), approve)
    l.steps, l.waited, l.typed, l.prior, l.meant, l.served = [], 0.0, None, {}, None, 0
    try: l.act(dict(do="click", id=7), w)
    except pilot.Stop as e: return done, str(e)
    return done, ""


kind, pilot.native.kind = pilot.native.kind, lambda *_: ""
check("a yes counts while the window stays as it was", asked(lambda w: None) == (["click"], ""), asked(lambda w: None))
for name, change in (("another row is selected", lambda w: w.rows[0].update(selected=False)), ("a field changes", lambda w: w.rows[1].update(value="Theo")), ("the status text changes", lambda w: w.labels.__setitem__(0, "Busy")),
                     ("text changes that the brain is not told", lambda w: w.labels.__setitem__(1, "Priority")), ("the title bar changes", lambda w: w.rows[8].update(value="Other Desk"))):
    done, why = asked(change); check(f"it is dropped when {name}", not done and "approval was dropped" in why, (done, why))


def halfway(first, second):
    """He says stop in the middle of the second step. Is something there that no finished step tells of, and can it go again?"""
    w, todo = window(), [dict(ok=True, ms=1, text="", data={}), None]
    def call(tool, **k):
        got = todo.pop(0) if tool in ("type_text", "set_value", "click") else dict(ok=True, ms=1, text="", data={})
        if got is None: raise pilot.Halt("he said stop")
        return got
    l = pilot.TerpPilot(Fake(call=call), Fake(), lambda *a: True); l.steps, l.even, l.waited, l.typed, l.prior, l.meant, l.served = [], 0, 0.0, None, {}, None, 0; l.past.begin(); out = [l.midway()[0]]
    for step in (first, second):
        try: l.act(step, w)
        except pilot.Halt: pass
        out.append((len(l.steps), l.midway()[0]))
        if len(out) == 2: l.past.add("went", "Went back to where you were.", lambda: None); out.append(l.midway()[0])
    return out
got = halfway(dict(do="click", id=5), dict(do="click", id=6)); check("stopped in the middle of a step: that is known, and after a finished one it is not", got == [False, (1, False), False, (1, True)], got)


def adding(kids, value="Hi Theo"):
    """Words are to be added to a box of a Firefox that is worked through the driver, which only takes all of a text anew. What was put in, and why not."""
    import page
    w, done = window(), []; w.rows[1].update(value=value); box = Fake(kids=kids)
    for n, x in enumerate(kids): x.next = kids[n + 1] if n + 1 < len(kids) else None
    real = page.client, pilot.knobs.element, pilot.native.kind; pilot.knobs.element, pilot.native.kind = lambda *_: box, lambda *_: "MozillaWindowClass"
    page.client = lambda: Fake(RawViewWalker=Fake(GetFirstChildElement=lambda e: next(iter(e.kids), None), GetNextSiblingElement=lambda e: e.next))
    l = pilot.TerpPilot(Fake(call=lambda tool, **k: done.append((tool, k.get("value"))) or dict(ok=True, ms=1, text="", data={})), Fake(), lambda *a: True); l.steps, l.waited, l.typed, l.prior, l.meant, l.served = [], 0.0, None, {}, None, 0
    try: l.act(dict(do="set", id=1, value="see you", add=True), w); return done, ""
    except pilot.Stop as e: return done, str(e)
    finally: page.client, pilot.knobs.element, pilot.native.kind = real
part = lambda kind, *kids: Fake(CurrentControlType=kind, kids=kids)
got = adding([part(50020), part(50005, part(50020))]); check("Firefox: a box with a link in it is not written anew to add a few words", got[0] == [] and "links" in got[1], got)
got = adding([part(50020)]); check("  one with bare text in it is", got == ([("set_value", "Hi Theo see you")], ""), got)
w = window(); w.hands = Fake(call=lambda tool, **k: dict(ok=True, ms=1, text="", data={}))
for name, says in (("MozillaWindowClass", "Firefox holds"), ("Notepad", "to the end")):
    pilot.native.kind = lambda *_: name
    try: pilot.knobs.seek(w, "Theo's invoice"); got = ""
    except ValueError as e: got = str(e)
    check(f"words that are not there, in a {name}: it says how far it looked", says in got, got)
pilot.native.kind = kind


# ---- when an answer is over ---------------------------------------------------
class Out:
    """What a program writes, line by line. "late" lines are the ones nobody should have to wait for."""
    def __init__(self, *lines): self.lines, self.read = list(lines), 0
    def readline(self):
        if not self.lines: return b""
        self.read += 1; return json.dumps(self.lines.pop(0)).encode() + b"\n"


ev = lambda **e: dict(type="stream_event", event=e)
def message(text, why="end_turn"): return [ev(type="message_start"), *[ev(type="content_block_delta", delta=dict(type="text_delta", text=t)) for t in text], ev(type="message_delta", delta=dict(stop_reason=why)), ev(type="message_stop")]


def claude(*lines):
    b = brain.ClaudeBrain.__new__(brain.ClaudeBrain); b.asked, b.err, b.door, b.stops, b.stopped = True, [], threading.Lock(), 0, 0; b.p = Fake(stdin=io.BytesIO(), stdout=Out(*lines)); return b


b = claude(*message(["click ", "5"]), dict(type="result", result="click 5"), *message(["look"]), dict(type="result", result="look")); r = b.ask("one")
check("Claude: over with its last word, not when the program reports it", r["text"] == r["final"] == "click 5" and b.p.stdout.lines[0]["type"] == "result", (r, b.p.stdout.lines[:1]))
r = b.ask("two"); check("and the report that comes late is not taken for the next answer", r["text"] == "look", r)
b = claude(*message(["Let me see. "], "tool_use"), dict(type="user"), *message(["It is 3.14."]), dict(type="result", result="It is 3.14.")); r = b.ask("search")
check("a search in the middle does not end it, and only what comes after it is the answer", r["final"] == "It is 3.14." and r["text"] == "Let me see. It is 3.14.", r)
b = claude(*message(["No"], "refusal"), dict(type="result", is_error=True, result="see /legal/aup"))
try: b.ask("x"); check("a refusal is still one", False)
except brain.Refused: check("a refusal is still one", True)
b = claude(*message(["ok"])); b.ask("x")
try: b.ask("y"); check("a program that ended is noticed at the next question", False)
except RuntimeError as e: check("a program that ended is noticed at the next question", "exited" in str(e), e)

item = lambda text, phase: dict(method="item/completed", params=dict(item=dict(type="agentMessage", text=text, phase=phase)))
word = lambda text: dict(method="item/agentMessage/delta", params=dict(delta=text)); over = dict(method="turn/completed", params=dict(turn=dict(status="completed")))


hooks = threading.Event()
def codex(*lines):
    """It answers a question only after that was put, and his hooks begin only when hooks is set."""
    class Tells(Out):
        def readline(self):
            m = self.lines[0] if self.lines else {}
            while "result" in m and b'"id": %d,' % m["id"] not in b.p.stdin.getvalue() or m.get("method") == "hook/started" and not hooks.is_set(): time.sleep(.005)
            m.setdefault("params", {})["threadId"] = "t"; return Out.readline(self)
    b = brain.CodexBrain.__new__(brain.CodexBrain); b.fine, b.effort = b.FINE, "low"; b.p = Fake(stdin=io.BytesIO(), stdout=Tells(*lines), kill=lambda: None); hooks.clear(); b.up(); b.sides = [brain.Side("t")]; return b


b = codex(dict(id=1, result={}), word("Looking. "), item("Looking.", "commentary"), word("click 5"), item("click 5", "final_answer"), dict(method="hook/started"), dict(id=9, method="hook/ask"), dict(method="hook/completed"), over,
          dict(id=2, result={}), word("look"), item("look", None), over)
r = b.ask("one"); check("ChatGPT: over with its last word, before his own Codex hooks have run", r["final"] == "click 5" and b.p.stdout.lines[0]["method"] == "hook/started", (r, b.p.stdout.lines[:1]))
hooks.set(); r = b.ask("two"); sent = [json.loads(x) for x in b.p.stdin.getvalue().splitlines()]
check("the next turn begins when they are done", r["text"] == "look" and [m.get("method") for m in sent] == ["turn/start", None, "turn/start"], (r, sent))
check("and whatever it asks for meanwhile gets a no", sent[1]["id"] == 9 and "error" in sent[1], sent)
time.sleep(.05); check("an older Codex that does not say which message is the last still works", not b.p.stdout.lines and not b.late, b.p.stdout.lines)


# ---- no thinking first ----------------------------------------------------------
class Asked:
    long, short = 10 ** 9, True
    def __init__(self, hurry): self.hurry, self.got = hurry, []
    def ask(self, text, on_text=None, picture=None): self.got.append(text); on_text("nonsense {\"do\":\"dance\"}\n" if len(self.got) == 1 else "fail \"no\"\n"); return dict(text="", final="")


page = Fake(at=dict(window_id=1), read=lambda: None, rows={}, text="", describe=lambda: "A window.", title="")
for hurry in (brain.HURRY, ""):
    one = Asked(hurry); pilot.TerpPilot(Fake(), one, lambda *a: False).run("press it", page)
    check(f"{'Claude is told to answer directly, but may think after something went wrong' if hurry else 'others are told nothing'}", len(one.got) == 2 and one.got[0].endswith("Answer directly without deliberating.") == bool(hurry) and "Answer directly" not in one.got[1], one.got)
check("a hard question is still thought about", "Answer directly" not in open(Path(brain.__file__).parent / "app.py", encoding="utf-8").read())
def full(sent, window, key=None):
    b = brain.OpenBrain("m", "r", "http://127.0.0.1:9/v1", key=key, context=131072, client=Fake()); l = pilot.TerpPilot(Fake(), b, None); l.shown, l.sent = (b, 0, 0, "x" * window), sent
    return pilot.full(l)


seen = [full(sent, window) for sent, window in ((29_000, 1500), (31_000, 1500), (60_000, 25_000), (101_000, 25_000), (161_000, 60_000))]
check("a model at home gets a clean conversation early, but not after every request in a big window", seen == [False, True, False, True, True], seen)
check("and one with a key as late as before", not full(159_000, 1500, "PATH") and full(161_000, 1500, "PATH"))
# ---- the right press, told in other words than its check ----------------------------
import proof
proof.native = Fake(u=Fake(IsWindow=lambda h: True), popups=lambda h: [], title=lambda h: "", message=lambda h: ("",), says=lambda h: False)


def page(*rows, url="https://example.com/a", title="A", text=()):
    """A web page: rows of (number, role, name[, on[, where it leads]]), one below the other."""
    body = [dict(id=i, role=role, label=label, value=(more[1:] or [""])[0], selected=(more[:1] or [None])[0], enabled=True, at=(0, 30 * n, 90, 30 * n + 20)) for n, (i, role, label, *more) in enumerate(rows)]
    body += [dict(id=900 + n, role="Text", label=t, value="", selected=None, enabled=True, at=(0, 600, 90, 620)) for n, t in enumerate(text)]
    w = pilot.Window(None, 1, 1); w.tap, w.body, w.url, w.title = True, body, url, title; w.rows = {r["id"]: r for r in body if r["role"] != "Text"}
    w.labels = []; w.text = "\n".join([title, url] + [r["label"] for r in body]); return w


def refused(says, *typed):
    """What a form with these words in its boxes is taken to say against them once Save was pressed."""
    had = [(n, "Edit", f"Box {n}") for n in range(2, 2 + len(typed))] + [(1, "Button", "Save")]
    return proof.Press(dict(do="click", id=1), "Save", page(*had), [dict(do="set", id=n, value=t) for n, t in enumerate(typed, 2)]).complaint(page(*had, text=(says,)))
trip = "Weekend in Barcelona"
check("a no that begins with his own words is a no", refused(trip + " already exists.", trip) and refused(trip + " is already taken", trip) and refused("The wrong trousers already exists", "The wrong trousers"), refused(trip + " already exists.", trip))
check("and his own words are none, also with a name before them or two of them in one line", not refused("The wrong trousers", "The wrong trousers") and not refused("Ada: I was wrong about this film", "I was wrong about this film")
      and not refused("Something went wrong cannot come", "Something went wrong", "cannot come"), refused("Something went wrong cannot come", "Something went wrong", "cannot come"))


def meant(was, now, check, id=1, goal="", steps=()): return proof.Press(dict(do="click", id=id), was.rows[id]["label"], was, steps).meant(check, now, goal)
def one(label): return page((1, "Button", label))


like = page((1, "Button", "Like 41"), (2, "Button", "Like 41"), (3, "Button", "Share")); on = dict(id=1, selected=True)
check("of two buttons with one name the one that was pressed counts", meant(like, page((7, "Button", "Like 42"), (2, "Button", "Like 41"), (3, "Button", "Share")), on))
check("and not the other", not meant(like, page((1, "Button", "Like 41"), (8, "Button", "Like 42"), (3, "Button", "Share")), on) and not meant(like, page((9, "Button", "Like 41"), (8, "Button", "Like 42"), (3, "Button", "Share")), on))
check("a like that went down is not one", not meant(like, page((7, "Button", "Like 40"), (2, "Button", "Like 41"), (3, "Button", "Share")), on))
check("another button in its place says nothing about it", not meant(page((1, "Button", "Next")), page((5, "Button", "Delete all")), on) and not meant(page((1, "Button", "Follow Ada"), (2, "Button", "Follow Bo")), page((6, "Button", "Follow Bo")), on))
film = page((1, "Button", "Play (k)"), text=["Autoplay is on. Pause between songs"])
check("play that turned into pause", meant(film, page((1, "Button", "Pause (k)"), text=["Autoplay is on. Pause between songs"]), dict(shows="Pause")))
check("also in Spanish", meant(page((1, "Button", "Reproducir (k)")), page((4, "Button", "Pausa (k)")), on))
check("but not a clock on the button that runs anyway", not meant(page((1, "Button", "Play 0:41")), page((1, "Button", "Play 0:42")), on))
check("nor a button that wants a sign-in", not meant(page((1, "Button", "Follow")), page((1, "Button", "Sign in")), on) and not meant(page((1, "Button", "Follow")), page((1, "Button", "Follow failed")), dict(gone="Follow")))
check("a box that was ticked already and is not any more", not meant(page((1, "CheckBox", "VIP", True)), page((1, "CheckBox", "VIP", False)), on))
news = page((1, "Hyperlink", "Notifications", None, "https://example.com/i/notifications"), (2, "Hyperlink", "Home", None, "https://example.com/home")); there = page((5, "Hyperlink", "Home"), url="https://example.com/i/notifications", title="Notifications")
check("an address written another way", meant(news, there, dict(address="/home" "/notifications")) and meant(news, there, dict(address="example.com/notifications/")))
check("not another place, another site or a sign-in", not any((meant(news, there, dict(address="/settings/notifications/all")), meant(news, there, dict(address="other.com/notifications")), meant(news, there, dict(address="ample.com/notifications")), meant(news, page(url="https://example.com/login?next=/notifications"), dict(address="/x/notifications")),
      meant(news, page(url="https://example.com/home", title="Home"), dict(address="/home" "/notifications")))))
check("a tab that was open already, for a check on it that holds", meant(page((1, "TabItem", "Drafts", True), text=["No drafts"]), page((1, "TabItem", "Drafts", True), text=["No drafts"]), dict(shows="No drafts")))
row = page((1, "ListItem", "Invoice", True)); check("a row that was marked already is not opened by that", not meant(row, row, dict(shows="Invoice")) and meant(row, row, on))
dead = page((1, "Hyperlink", "Drafts", None, "https://example.com/drafts#"), url="https://example.com/drafts#"); check("a link that leads nowhere is not where he is", not meant(dead, dead, dict(address="/drafts")))
check("nor a press on an open tab a proof that what was typed is saved", not proof.Press(dict(do="click", id=1), "Drafts", page((1, "TabItem", "Drafts", True), (2, "Edit", "Name")), [dict(do="set", id=2, value="Ada Lovelace")]).meant(dict(shows="Ada Lovelace"), page((1, "TabItem", "Drafts", True), (2, "Edit", "Name"), text=["Ada Lovelace"])))
big = page(*[(n, "Button", f"Like {n}") for n in range(1, 1501)]); after = page(*[(n + 2000, "Button", f"Like {n + (n == 700)}") for n in range(1, 1501)]); t = time.perf_counter(); seen = meant(big, after, dict(id=700, selected=True), 700); t = time.perf_counter() - t
check(f"1500 buttons drawn anew: the right one is found in under a quarter of a second ({1000 * t:.0f} ms)", seen and t < .25, (seen, t))
check("a number he said himself has to be reached, one that was only guessed has not", not meant(one("Volume 50"), one("Volume 60"), dict(shows="Volume 70"), goal="Turn the volume to seventy") and meant(one("Votes 4"), one("Votes 6"), dict(shows="Votes 5"), goal="Vote for it"))
check("a price, a share or a clock that moves says nothing about the press", not any(meant(one(a), one(b), on) for a, b in (("Buy 30", "Buy 31"), ("Kaufen 30", "Kaufen 31"), ("Bid 12", "Bid 13"), ("Lamp $30", "Lamp $31"), ("Upload 40%", "Upload 41%"), ("Record 5 s", "Record 6 s"))))
cats = page((1, "Hyperlink", "New", None, "https://example.com/r/dogs/new"), url="https://example.com/r/dogs"); dogs = page((9, "Button", "Sort"), url="https://example.com/r/dogs/new", title="Dogs")
check("nor is the new page of the dogs the one of the cats", not meant(cats, dogs, dict(address="/r/cats/new"), goal="Show me the new cats") and meant(cats, dogs, dict(address="/pets/dogs/new"), goal="Show me the new dogs"))
tabs = page((1, "TabItem", "Drafts", True), (2, "Button", "Save")); check("an open tab is no proof for the press before it", not any(meant(tabs, tabs, x, steps=[dict(do="click", id=2)]) for x in (on, dict(shows="Drafts"))) and meant(tabs, tabs, on, steps=[dict(do="scroll", way="down")]))
turn = lambda a, b: proof.Press(dict(do="click", id=1), a, one(a)).turned(one(b)); check("a follow that was taken back is seen, a button that says Saved for a moment is none of that", (turn("Follow", "Following"), turn("Follow", "Follow"), turn("Save", "Saved"), turn("Copy", "Copy"), turn("Play", "Pause")) == (True, False, None, None, None))


def went(link, url, title, *text): return proof.Press(dict(do="click", id=1), link, page((1, "Hyperlink", link))).went(page(url=url, title=title, text=text))
check("an article about an error is no error page", went("How to fix error 0x80070005", "https://example.com/fix-error-0x80070005", "How to fix error 0x80070005", "How to fix error 0x80070005", "By Ada") and went("#404 Crash at start", "https://example.com/issues/404", "Crash at start"))
check("but a page that is not there, or wants a sign-in, is one", not went("Notifications", "https://example.com/login?next=/notifications", "Notifications") and not went("How to fix error 5", "https://example.com/fix", "404 Not found") and not went("Fix it", "https://example.com/fix", "Example", "Something went wrong"))
check("nor is a login page the Login history, but it is what Login opens", not went("Login history", "https://example.com/login?next=/history", "Example") and not went("Sign-in activity", "https://example.com/signin", "Example")
      and went("Login", "https://example.com/login", "Login") and went("Login history", "https://example.com/login-history", "Login history"))
way = proof.turned_on
check("add and remove, turn on and turn off, full screen and out of it", [way(*x) for x in (("Add to favorites", "Remove from favorites"), ("Remove from Watch later", "Add to Watch later"), ("Turn on Bluetooth", "Turn off Bluetooth"), ("Turn camera off", "Turn camera on"), ("Full screen (f)", "Exit full screen (f)"), ("Exit full screen", "Full screen"))] == [True, False, True, False, True, False])
check("not the button of another thing", not any(way(*x) is not None for x in (("Turn on Bluetooth", "Turn off Wi-Fi"), ("Add to favorites", "Remove from list"), ("Turn on", "Turn on"), ("Full screen", "Exit"))))
check("a no written with can't or won't is one", refused("You can't use this name", "Ada") and refused("The file won\u2019t be saved here", "Ada") and not refused("Saved in Cantor's folder", "Ada"))
check("but what he will not see any more after Hide or Mute is no refusal", not any(refused(t, "Ada") for t in ("You won't see this post again", "We won\u2019t show you ads like this", "You won't be notified about this chat", "You won't get notifications from Bo")) and refused("Your changes won't be saved", "Ada") and refused("You won't see this post again. Error 5", "Ada"))


def slow(change, hung, wait=0.0):
    """An app that is busy: it shows the result only from this look on, and each look takes so long. How often was it looked at, and what is missing at the end?"""
    n, was = [0], pilot.native
    def read():
        n[0] += 1; time.sleep(wait)
        if hung and n[0] < change: raise pilot.Stop("cannot read the window: no answer")
        w.text = "Ada" if n[0] >= change else "nobody"
    w = Fake(at=dict(window_id=1), rows={}, text="", title="", read=read, holds=lambda x: pilot.Window.holds(w, x)); l = pilot.TerpPilot(Fake(), Fake(), None)
    pilot.native = Fake(u=Fake(IsWindowVisible=lambda h: True, IsWindow=lambda h: True, IsHungAppWindow=lambda h: hung))
    try: return l.shows(w, [dict(shows="Ada")])
    finally: pilot.native = was


check("one look that takes longer than the whole wait is not the last one", slow(2, False, 1.6) == [])
check("an app that answers nobody while it saves gets its time", slow(40, True) == [])
check("and one that never shows it is given up", slow(10 ** 9, False) == [dict(shows="Ada")])


def gone():
    """The browser goes away between the press on an open tab and the look at it."""
    def read(): raise pilot.Stop("the window is gone")
    l = pilot.TerpPilot(Fake(), Fake(), None); l.pressed = proof.Press(dict(do="click", id=1), "Drafts", tabs); w = page((1, "TabItem", "Drafts", True)); w.read = read; return l.shows(w, [on])


check("a window that cannot be read proves nothing", gone() == [on])
check("a check in no known form is no reason to stumble", not any(meant(like, like, x) for x in ({}, dict(id=99, selected=True), dict(shows=""), dict(gone=""), dict(address=""), dict(changed=None), 5)))
print(f"{good}/{good + bad}"); sys.exit(bool(bad))
