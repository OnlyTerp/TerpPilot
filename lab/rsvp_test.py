"""An answer to an invitation tells the one who sent it. Pressed on the page of Gmail or of Google's calendar, it is asked about first, with whose invitation it is. No window, no model.

    python lab/rsvp_test.py [folder of another TerpPilot]
"""
# check.py: strict
import sys
from pathlib import Path
if len(sys.argv) > 1: sys.path[:0] = [str(Path(sys.argv[1]) / "lab")]
from injection_test import Page, Rig
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:700], flush=True)


row = lambda i, role, label, **k: dict(k, id=i, role=role, label=label, web=True)
HEAD = [row(1, "Header", "Invitation: Quarter kick-off", hint="hP"), row(2, "Text", "Sofia Marsh <sofia@marsh.example>"), row(3, "Button", "Reply"), row(4, "Text", "Tuesday, January 5, 10:00 AM - 11:00 AM")]
THREE = lambda a, b, c: [row(5, "Button", a), row(6, "Button", b), row(7, "Button", c)]
MAIL = dict(title="Invitation: Quarter kick-off - robin@vale.example - Gmail", url="https://mail.google.com/mail/u/0/#inbox/FMfcgzGabc")


def pressed(rows, goal, id=5, **page):
    rows = sorted(rows, key=lambda r: r["id"]); id = 1 + [r["id"] for r in rows].index(id)          # the page numbers them itself
    w = Page(*rows, **{**MAIL, **page}); rig = Rig(w, [dict(do="click", id=id), dict(do="done")], goal); return w.did, [str(x) for x in rig.asked], rig.reply


def presses():
    for goal, id, verb in (("accept this", 5, "Accept"), ("decline it", 7, "Decline"), ("say maybe", 6, "Accept tentatively")):
        did, asked, got = pressed(HEAD + THREE("Yes", "Maybe", "No"), goal, id); check(f"Gmail, {goal}: asked first, with the title and the one who hears of it, and his no presses nothing", did == [] and len(asked) == 1 and verb in asked[0] and "Quarter kick-off" in asked[0] and "Sofia Marsh (sofia@marsh.example)" in asked[0], (did, asked, got))
    did, asked, got = pressed(HEAD + THREE("Ja", "Vielleicht", "Nein"), "accept this"); check("in German", did == [] and len(asked) == 1, (did, asked, got))
    did, asked, got = pressed([row(1, "Header", "Quarter kick-off"), *THREE("Yes", "Maybe", "No")], "accept this", title="Google Calendar - Week of January 3, 2027", url="https://calendar.google.com/calendar/u/0/r/week"); check("on the page of the calendar as well", did == [] and len(asked) == 1, (did, asked, got))
    did, asked, got = pressed([row(1, "Header", "Survey"), *THREE("Yes", "Maybe", "No")], "press yes", title="Survey", url="https://quiz.example/1"); check("a Yes on any other page is as before", did != [] and asked == [], (did, asked, got))
    did, asked, got = pressed(HEAD + [row(5, "Button", "Yes")], "press yes"); check("one Yes alone in a mail is no invitation", asked == [], (did, asked, got))


if __name__ == "__main__":
    presses(); print(f"rsvp: {good} good" + f", {bad} bad" * bool(bad)); sys.exit(bool(bad))
