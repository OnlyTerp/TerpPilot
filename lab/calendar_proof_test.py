"""An order to put, move or send something ends as done only when it stands there. Pretend windows, a pretend Thunderbird and a planner with written answers: no window, no model.

    python lab/calendar_proof_test.py
"""
from here import LAB, ROOT
import datetime as dt, json, sys
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import mailweb, native, pilot
from pc import Trouble
good = bad = 0
NOW = dt.datetime.now(); DAY = NOW + dt.timedelta((4 - NOW.weekday()) % 7 or 7); LUNCH = DAY.replace(hour=12, minute=30, second=0, microsecond=0)


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


class Brain:
    """Gives the answers it was given, and then the last one again."""
    long, name, short, slow, dropped, knows = 10 ** 9, "written", True, False, False, ""
    def __init__(s, *answers): s.answers, s.asked = list(answers), []
    def ask(s, text, on_text=None, picture=None):
        s.asked.append(text); out = s.answers.pop(0) if len(s.answers) > 1 else s.answers[0]; on_text and on_text(out); return dict(text=out, final=out, first=0, total=0)
    def gone(s): return False
    def drop(s): return False
    def close(s): pass


class Program:
    """Thunderbird as the steps see it: mails that open, and a calendar file."""
    NAME, EXE = "Thunderbird", {"thunderbird.exe"}
    def __init__(s, web): s.web, s.entries, s.sent, s.deaf = web, [], [], False; s.store = Fake(entries=lambda a, b: [({}, t, x, y) for t, x, y in s.entries], me=lambda: set())
    def there(s): return True
    def calendar_shows(s): return False
    def about(s, goal, now): return ""
    def serve(s, step, window):
        if step["act"] == "find": s.web.outcome = 'I opened it: "Lunch on Friday?" from Maya Lind'; return s.web.outcome
        if step["act"] == "send": s.sent.append(1); return s.web.says("Sent to Maya Lind.")
        return s.web.says("Your email to Maya Lind is written and not sent.")
    def add(s, e, now):
        if s.deaf: raise Trouble("I saved it, and the calendar does not show it at that time. Look there before trying again")
        s.entries.append((e["title"], e["start"], e["end"]))


def run(goal, *answers, press=lambda p, w: None, app="thunderbird.exe", deaf=False, rows=(), quick=False):
    here = native.u.GetDesktopWindow(); native.kind, native.press, native.popups, native.title = lambda *_: "", lambda *_: False, lambda *_: [], lambda *_: ""
    w = pilot.Window(None, 1, here); w.title, w.app, w.options, w.snapshot, w.at, w.labels = "Lunch on Friday? - Mozilla Thunderbird", app, {}, "s", dict(window_id=here, pid=1), ["Ready"]
    w.real = {1: dict(role="Edit", label="Title", value="", enabled=True), 2: dict(role="Button", label="Save and Close", enabled=True), 3: dict(role="Button", label="New Event", enabled=True)} | {10 + n: dict(role="Text", label=x, enabled=True) for n, x in enumerate(rows)}
    def read(): w.rows = {i: dict(r) for i, r in w.real.items()}; w.text = "\n".join([f"{r['label']}\n{r.get('value') or ''}" for r in w.rows.values()] + w.labels); return w
    def call(what, **k):
        id = int(str(k.get("element_token", "s:0")).split(":")[1])
        if what == "click": press(host.program, id)
        if what == "set_value": w.real[id]["value"] = k["value"]
        return dict(ok=True, ms=1, text="", data={})
    w.read = read; read(); brain, asked = Brain(*[x if isinstance(x, str) else json.dumps(x) for x in answers]), []; L = pilot.TerpPilot(Fake(call=call), brain, lambda *_: True)
    desk = Fake(describe=lambda w: "", current=lambda: w, front=here, windows=lambda: [dict(app_name=app, window_id=here, pid=1)])
    host = Fake(terppilot=L, hands=L.hands, desktop=desk, push=lambda **m: None, approve=lambda what, item="", **k: asked.append((what, item)) or True, private=lambda: None, log=lambda *a, **k: None, shown=0, said="", asked=goal, order="", system=None, addons={}, near={}, title=lambda n: n)
    web = mailweb.Mailweb(host); host.program = program = Program(web); program.deaf = deaf; web.app.of = lambda window: program if window is not None and window.app in program.EXE else None; web.app.running = lambda: None
    host.addons["mailweb"] = host.mailweb = web; host.owner = lambda do: next((a for a in host.addons.values() if do in a.DO), None); host.quick = (lambda t, w: web.quick(pilot.reflex.plain(t), w)) if quick else lambda *a: None; L.host = host
    r = L.run(goal, w, 8, desk, []); return r, program, brain


LUNCHES = "put lunch with Maya on Friday at half twelve"
FIND, DONE = '{"do":"mail","act":"find","from":"Maya Lind","words":"Lunch on Friday?"}', '{"do":"done","say":"Maya Lind\'s email Lunch on Friday? is open."}'
EVENT = dict(do="event", title="Lunch with Maya", when=f"{LUNCH:%Y-%m-%d %H:%M}")


def requests():
    r, p, b = run(LUNCHES, FIND + "\n" + DONE, DONE); check("only the mail was opened: never done, and it says that it is not in the calendar", r["status"] not in ("done", "answer") and not p.entries and "not in your calendar" in r["say"], r)
    check("and the step for a new entry is offered from the start, though he says no word of a calendar", '"do":"event"' in b.asked[0], b.asked[0][-600:])
    check("the brain is told once that the order is still open", any("that is not done" in x for x in b.asked) and len(b.asked) < 5, len(b.asked))
    r, p, b = run(LUNCHES, FIND + '\n{"do":"done","expect":[{"shows":"Ready"}],"say":"Lunch with Maya is on Friday."}'); check("nor with a check that holds for something else", r["status"] != "done", r)
    r, p, b = run(LUNCHES, FIND, '{"do":"answer","say":"Lunch with Maya is in your calendar."}'); check("nor as an answer that says so", r["status"] not in ("done", "answer"), r)
    r, p, b = run(LUNCHES, FIND + "\n" + DONE, json.dumps(EVENT) + '\n{"do":"done"}'); check("told, it does it, and then it is done", r["status"] == "done" and p.entries == [("Lunch with Maya", LUNCH, LUNCH + dt.timedelta(hours=1))] and "is in your calendar" in r["say"], (r, p.entries))
    r, p, b = run(LUNCHES, json.dumps(EVENT) + '\n{"do":"done"}'); check("the right step at once: done, with no question more", r["status"] == "done" and len(b.asked) == 1, (r, len(b.asked)))
    r, p, b = run(LUNCHES, json.dumps(EVENT) + '\n{"do":"done"}', '{"do":"done","say":"It is in there."}', deaf=True); check("the calendar did not take it: not done, whatever the brain says", r["status"] != "done" and not p.entries, r)
    hand = '{"do":"click","id":3}\n{"do":"set","id":1,"value":"Lunch with Maya"}\n{"do":"done","expect":[{"shows":"Lunch with Maya"}],"say":"Lunch with Maya is on Friday."}'
    r, p, b = run(LUNCHES, hand); check("a form that is filled in is no entry", r["status"] != "done", r)
    r, p, b = run(LUNCHES, hand.replace('{"do":"done"', '{"do":"click","id":2}\n{"do":"done"'), press=lambda p, id: id == 2 and p.entries.append(("Lunch with Maya", LUNCH, LUNCH)))
    check("done by hand, and the calendar file has it: nobody says that it is not there", "not in your calendar" not in r["say"] and "not saved" not in r["say"], r)
    r, p, b = run("send it", FIND + '\n{"do":"done","say":"It is sent."}', DONE); check("a mail that was only opened is not sent", r["status"] != "done", r)
    r, p, b = run("send it", '{"do":"mail","act":"send"}\n{"do":"done"}'); check("a mail that went out is", r["status"] == "done" and p.sent and "Sent to Maya" in r["say"], r)
    r, p, b = run("send it", '{"do":"mail","act":"send"}\n{"do":"done","expect":[{"shows":"Sent to Maya Lind."}],"say":"Sent."}'); check("it went out and was read back: words that no window shows make no doubt of it", r["status"] == "done" and p.sent and "Sent to Maya" in r["say"], r)
    r, p, b = run("send it", '{"do":"mail","act":"reply","text":"Yes"}\n{"do":"done","expect":[{"shows":"Sent to Maya Lind."}],"say":"It is sent."}', DONE); check("only written: that is not sent, whatever is claimed", r["status"] != "done" and not p.sent, r)
    r, p, b = run("move the 3 o'clock to tomorrow", FIND + "\n" + DONE, DONE); check("nor is a meeting moved by a look at a mail", r["status"] != "done" and "moved" in r["say"], r)
    r, p, b = run("find the last mail from Maya about lunch", FIND + "\n" + DONE); check("he only wanted to see the mail: done, at once", r["status"] == "done" and len(b.asked) == 1, r)
    r, p, b = run("what does Maya want", FIND, '{"do":"answer","say":"Maya asks for lunch on Friday."}'); check("a question is answered", r["status"] == "answer", r)
    r, p, b = run(LUNCHES, FIND, '{"do":"ask","say":"At which place?"}'); check("a question back stays one", r["status"] == "ask", r)


def orders():
    now = dt.datetime(2026, 12, 30, 10)
    for said, want in {"put lunch with Maya on Friday at half twelve": "calendar", "add dentist to my calendar for Thursday at 3": "calendar", "put it in my calendar": "calendar", "can you schedule a call with Omar tomorrow at 4 pm": "calendar", "move the 3 o'clock to tomorrow and tell them": "moved", "push my ten thirty meeting back an hour": "moved", "send it": "mail", "reply that Thursday works": "mail",
                       "open the mail from Maya and then put lunch on Friday at noon in my calendar": "calendar", "what is on Friday": None, "find the mail from Maya": None, "did you put lunch in my calendar": None, "don't send it": None, "put milk on my shopping list": None, "add a reminder for Friday at 3": None, "put the window on the left": None, "move the file to documents": None, "open my calendar": None, "put on some music": None, "push the changes to main": None, "add a card for Friday at 3 on the board": None, "put the phone on silent": None, "add tomorrow's numbers to the total": None, "set up the printer": None, "make the text bigger": None}.items():
        got = mailweb.ordered(said, now); check(f"ordered: {said}", (got and got[0]) == want, got)
    for label, want in {"12:30pm to 1:30pm, Lunch with Maya, Robin Vale, No location, January 1, 2027": True, "Lunch with Maya, 12:30 PM to 1:30 PM, Friday, January 1, 2027, By Robin Vale, Busy": True, "12:30pm to 1:30pm, Lunch with Maya, Robin Vale, No location, January 2, 2027": False, "1:30pm to 2:30pm, Lunch with Maya, Robin Vale, January 1, 2027": False, "12:30pm to 1:30pm, Lunch, Robin Vale, January 1, 2027": False, "12:30 bis 13:30 Uhr, Lunch with Maya, 1. Januar 2027": True, "Lunch with Maya": False, "Event saved": False}.items():
        got = mailweb.stands(label, "Lunch with Maya", dt.datetime(2027, 1, 1, 12, 30)); check(f"stands there: {label}", bool(got) == want, got)


if __name__ == "__main__":
    for part in [f for f in (requests, orders) if hasattr(mailweb, "ordered") or f is requests]: print("==", part.__name__); part()
    print(f"calendar proof: {good} good" + f", {bad} bad" * bool(bad)); sys.exit(bool(bad))
