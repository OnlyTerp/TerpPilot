"""Who gets a draft in web mail, as its card names them: everybody whom the page shows on the draft's own lines, and nobody out of the folders, the search box or the mail that is answered.

    python lab/receivers_test.py
"""
from here import LAB, ROOT
import contextlib, sys
from types import SimpleNamespace as Fake
from unittest.mock import patch
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import mailstore, mailweb, pilot, sight
from pc import Trouble
good = bad = 0


def no_window(window): raise OSError("no window here")
sight.capture = no_window




def check(what, ok, seen=""):
    global good, bad
    good += bool(ok); bad += not ok; print("PASS" if ok else "FAIL", what, "" if ok else f"| {seen}", flush=True)


def says(f, *a, **k):
    try: return f(*a, **k)
    except (Trouble, pilot.Stop) as e: return f"NO: {e}"
    except pilot.No: return "NO: he said no"


def receivers():
    """Everybody the page shows as one who gets it stands on the card, as it is written there."""
    A, B, G = "Ada Finch <ada@work.example>", "Bob Marsh", "all-staff"
    def go(*rows, subject=True, gap=0):
        """rows: (role, label[, value]); a list is one line."""
        out, y = [], 0
        for one in rows:
            if one == "gap": y += 80; continue
            for x, r in enumerate(one if isinstance(one, list) else [one]):
                r = ("Text", r) if isinstance(r, str) else r; out.append(dict(id=len(out) + 1, role=r[0], label=r[1], value=r[2] if len(r) > 2 else "", web=True, enabled=True, at=(x * 90, y, x * 90 + 80, y + 20), focused=False, hint=""))
            y += 26
        for r in ([("Edit", "Subject", "Salaries 2027")] if subject else []) + [("Edit", "Message Body", "Ada gets 5200.")]: out.append(dict(id=len(out) + 1, role=r[0], label=r[1], value=r[2], web=True, enabled=True, at=(0, y, 300, y + 20), focused=False, hint="")); y += 26
        w = Fake(body=out, title="Re: Salaries 2027 - me@work.example - Gmail", url="https://mail.google.com/mail/u/0/#inbox/x", at=dict(window_id=1), value_of=lambda r: r["value"]); w.steady = lambda: w
        m = mailweb.Mailweb(Fake(terppilot=Fake(check=lambda: None, window=None))); m.editor = lambda x: out[-1]; m.subject = lambda x: "Salaries 2027"; cards = []
        def ask(*a, picture=None, **k): cards.append(a); pictures.append(picture); raise pilot.No("x")
        m.ask = ask
        with patch.object(mailweb.mailattach, "existing", lambda *a: None), patch.object(mailweb.sentproof, "Ticket", lambda *a: Fake(warning="", approval=contextlib.nullcontext)): got = says(m.send, {}, w)
        return cards[0] if cards else got
    pictures = []
    cases = [("one alone", [A], []), ("a name in a line of its own", [A, B], [B]), ("a name in the same text", [f"{A}, {B}"], [B]), ("a group of one word", [A, G], [G]), ("a group in the same text", [f"{A}; {G}; {B}"], [G, B]), ("To and Cc", [["To", A], ["Cc", B]], [B]), ("To, Cc and Bcc", [["To", A], ["Cc", B], ["Bcc", G]], [B, G]),
             ("the name comes first", [[B, A]], [B]), ("a field that he typed into", [("Edit", "To", f"ada@work.example, {B}"), ("Edit", "Cc", G)], [B, G]), ("the blind one is only a name", [A, ("ComboBox", "Bcc recipients", "Eve Stone")], ["Eve Stone"]), ("a name is a button", [["To", ("Button", A), ("Button", B)]], [B]), ("a group is a button", [["To", A, ("Button", G)]], [G]),
             ("a name of one word", [A, "Bob"], ["Bob"]), ("a list item", [("ListItem", A), ("ListItem", B)], [B]), ("a room", [A, "Room 4 (12 people)"], ["Room 4 (12 people)"]), ("in another writing", [A, "Анна Белова"], ["Анна Белова"]), ("many", [f"Person {n} <p{n}@work.example>" for n in range(1, 13)] + [B], [B, "p1@", "p12@"]), ("fifty", [f"Person {chr(65 + n % 26)}{n} <p{n}@work.example>" for n in range(50)] + [G], [G, "p49@"])]
    for how, rows, want in cases:
        for subject in (True, False):
            got = go(*rows, subject=subject); check(f"who gets it, {how}{'' if subject else ', an answer without a subject'}", isinstance(got, tuple) and all(x in " ".join(got) for x in [*want, "@work.example"]) and "could not read all" not in got[1], got)
    for how, rows in {"collapsed": [A, "+3 more"], "collapsed, a button": [[A, ("Button", "+3 more")]], "3 others": [A, "and 3 others"], "in German": [A, "3 weitere"], "one that is too long": [A, "and everybody else who was ever asked about anything of this kind in the last nine years"]}.items():
        got = go(*rows); check(f"not all of them can be read, {how}: he is told", isinstance(got, tuple) and got[1].startswith("I could not read all receivers. ") and (how == "one that is too long" or "3" in " ".join(got)), got)
    got = go("Ada Finch <ada@work.example>", "to me", "Can you check this?", "Cheers", "Ada", "gap", [A, ("Button", "Type of response"), ("Button", "Cc"), ("Button", "Bcc")], subject=False); check("the mail that he answers is no list of receivers", isinstance(got, tuple) and got[0] == "Send your email to Ada Finch (ada@work.example)", got)
    # An answer under the mail itself, as the pages show it: each line close on the next, the search box, the folders, the sender and the text over it
    page_ = [("Edit", "Search mail", "from:(Rosa) keys"), ("Text", "Inbox 8 unread"), "Sent", "Family", "Keys", "Rosa Vega <rosa@vega.example>", "to me", ("Button", "Reply"), "I put your keys under the green pot.", "Or write to bob@stranger.example if the pot is gone again, he has the other ones."]
    for how, more in {"one alone": [], "a name beside": [B], "a name and a group": [B, G]}.items():
        got = go(*page_, [A, *more, ("Button", "Cc"), ("Button", "Bcc")], subject=False); text = " ".join(got) if isinstance(got, tuple) else got
        check(f"an answer under the mail itself, {how}: only those on its own line get it", isinstance(got, tuple) and all(x in text for x in more) and not any(x in text for x in ("Rosa", "Inbox", "Sent,", "Family", "Keys", "to me", "green pot", "stranger")), got)
    # What it could not read he sees: the lines over the text, as they stand on the page
    page_shot = np.random.default_rng(5).integers(0, 255, (600, 800, 3), dtype=np.uint8)
    with patch.object(sight, "capture", lambda w: (page_shot, (0, 0), 1.0, 1.0)):
        pictures.clear(); go(A, "+3 more"); check("not all of them can be read: the card shows those lines", len(pictures) == 1 and str(pictures[0]).startswith("data:image/jpeg;base64,"), str(pictures)[:80])
        pictures.clear(); go(A, B); check("all of them stand on the card: no picture", pictures == [None], str(pictures)[:80])
    pictures.clear(); got = go(A, "+3 more"); check("a window that gives no picture: he is told all the same", pictures == [None] and "could not read all" in got[1], got)
    many_ = mailstore.everybody([(f"Ada{i}", f"ada{i}@work.example") for i in range(9)]); check("nine people are no things", many_ == "Ada0, Ada1 and 7 more people", many_)
    got = go("To", B); check("nobody with an address: not sent", isinstance(got, str) and "cannot read who" in got, got)


if __name__ == "__main__":
    receivers(); print(f"receivers: {good} good" + f", {bad} bad" * bool(bad)); sys.exit(bool(bad))
