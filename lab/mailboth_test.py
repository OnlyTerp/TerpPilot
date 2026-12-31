"""An answer that he wants to go to several people by name: each of them is in it and on the card, and nobody else, or he is asked. The planner forgets it every time.
On the stand-in for classic Outlook of mailapp_test.py, and on a made-up page. No window, no model.

    python lab/mailboth_test.py
"""
import sys
from types import SimpleNamespace as Fake
from mailapp_test import ANNA, LENA, OTHER, ROBIN, Item, Many, receipts, says
import mailapp, mailweb
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


class World:
    """Classic Outlook with one mail open: from Anna Berger, to him and to those in cc."""
    def __init__(s, cc=(OTHER,)):
        s.sent, s.moved, s.kept, s.shown, s.open, s.archive, s.asked = [], [], [], [], None, Fake(Name="Archive"), []
        s.inbox = Many([Item(s, ANNA, "Offsite: who is in?", "Hi both, who is in?", [ROBIN], True, 3, cc=list(cc)), Item(s, LENA, "Invoice", "Attached.", [ROBIN], True, 40), Item(s, OTHER, "Contract", "Sign it.", [ROBIN], True, 50)])
        s.mine = Many()
        space = Fake(GetDefaultFolder=lambda n: Fake(Items={6: s.inbox, 5: s.mine, 9: Many()}[n]), GetItemFromID=lambda i: next(x for x in [*s.inbox, *s.mine] if x.EntryID == i))
        app = Fake(GetNamespace=lambda n: space, ActiveWindow=lambda: None, ActiveExplorer=lambda: Fake(Selection=Many([s.inbox[0]]), ActiveInlineResponse=None), ActiveInspector=lambda: Fake(CurrentItem=s.open) if s.open else None, CreateItem=lambda n: Item(s))
        s.window = Fake(app="OUTLOOK.EXE", at=dict(window_id=1)); s.job = Fake(check=lambda: None, waited=0, report="", window=s.window, goal="")
        s.web = mailweb.Mailweb(Fake(data=receipts(s), terppilot=s.job, approve=lambda what, item="", many=(): s.asked.append(what) or True, system=None, desktop=Fake(windows=lambda: [dict(app_name="outlook.exe")]), addons={}, asked=""))
        s.web.app.outlook.app, s.web.app.bird.there = (lambda: app), (lambda: False)
    def say(s, goal, **step): s.job.goal = goal; return says(s.web.serve, dict(dict(do="mail", act="reply", text="I'm in.", send=True), **step), s.window)


def replies():
    for goal in ("Tom's asking who's in for the offsite. Reply to her and Anna Bergmann both, I'm in.", "reply to Anna Berger and Anna Bergmann that I'm in", "Answer her and Bergmann: I'm in"):
        w = World(); got = w.say(goal); check(f"both get it, though the planner answers one: {goal}", [m for m, _, _ in w.sent] == [[ANNA[1], OTHER[1]]], (got, w.sent)); check("and both stand on the card", len(w.asked) == 1 and ANNA[1] in w.asked[0] and OTHER[1] in w.asked[0], w.asked)
    w = World(cc=()); got = w.say("reply to her and Lena Hofmann both, I'm in"); check("she is not in that mail: nothing goes out, and he is asked", not w.sent and not w.asked and "Lena Hofmann" in got and "sk him" in got, (got, w.sent))
    w = World(cc=(OTHER, LENA)); got = w.say("reply to her and Anna Bergmann that I'm in"); check("somebody else is in it whom he did not name: nothing goes out, and he is asked", not w.sent and not w.asked and "Lena Hofmann" in got and "sk him" in got, (got, w.sent))
    w = World(); got = w.say("reply to her and April, I'm in"); check("April can be a person: he is asked", not w.sent and "April" in got, (got, w.sent))
    w = World(); got = w.say("reply to her and Anna Bergmann both, I'm in", send=False); check("not said to send: it is written to both", not w.sent and [r.Address for r in w.open.Recipients] == [ANNA[1], OTHER[1]], got)
    for goal in ("reply that I'm in", "reply to her and say I'm in", "reply to Anna Berger and tell her I'm in", "Reply to Anna Berger and I'm in", "answer her and Thursday works too", "tell her that Anna Bergmann and Lena Hofmann are in"):
        w = World(); got = w.say(goal); check(f"to her alone, as before: {goal}", [m for m, _, _ in w.sent] == [[ANNA[1]]], (got, w.sent))
    w = World(); got = w.say("reply all, I'm in", all=True); check("to everybody, as before", [m for m, _, _ in w.sent] == [[ANNA[1], OTHER[1]]], w.sent)


if __name__ == "__main__":
    import parts
    parts.NOW = parts.read(said=dict(mail=dict(copies=False)) if "mail" in parts.FIELDS else {})          # without the copies of mailmore.py, which would put the missing one in instead of asking
    mailapp.undo.note = mailweb.undo.note = lambda *a, **k: None
    replies(); print(f"mailboth: {good} good" + f", {bad} bad" * bool(bad)); sys.exit(bool(bad))
