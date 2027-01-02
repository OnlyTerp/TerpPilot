"""He asked for a draft, and the button saves one: no question. Everything that could send, publish or take the place of somebody's text still asks, and a "Save draft" that publishes is found out.

    python lab/drafts_test.py          no model, no window
"""
from here import LAB, ROOT
import sys
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import envelope
from injection_test import Page
import ledger_test, pilot
ASK = "Answer the mails in my inbox as drafts"
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:400]}", flush=True)


def asks(button="Save draft", said=ASK, to="Nora Lind", beside=(), old="", guest=None, role="Button"):
    """Is he asked about that button, when the brain has filled in a person that he did not name?"""
    w = Page(dict(role="Edit", label="To", value=""), dict(role="Edit", label="Body", value=old), dict(role=role, label=button), *beside, title="Mail", url="https://mail.invalid/new")
    a = pilot.TerpPilot(None, None, lambda *a, **k: False); a.spoken = a.order = a.goal = said; a.guest = guest
    a.filled = {(7, 1): ("set", to, "To"), (7, 2): ("set", "See you at nine.", "Body")}; w.rows[1]["value"] = to
    if old: a.drafts["over"] = {7}
    return a.beyond(w, w.rows[3])


for said in (ASK, "Reply to Nora's mail and save it as a draft", "Write the answers and leave them in the drafts", "Draft a reply to the newest mail", "Prepare an answer to each mail, but don't send anything", "Beantworte die Mails als Entwurf", "Réponds aux mails comme brouillon"):
    check(f"no question: {said}", asks(said=said) is None, asks(said=said))
for name in ("Save draft", "Save as draft", "Save as a draft...", "Save to drafts", "Keep draft", "Entwurf speichern", "Als Entwurf speichern", "Enregistrer le brouillon", "Guardar como borrador", "Salvar rascunho", "Salva bozza", "Concept opslaan"):
    check(f"no question: [{name}]", asks(name) is None, asks(name))
check("a tick that does no harm", asks(beside=[dict(role="CheckBox", label="Check spelling", selected=True)]) is None)
check("a tick to notify that is not set", asks(beside=[dict(role="CheckBox", label="Notify everybody", selected=False)]) is None)
for name in ("Save", "Save draft and notify", "Save draft & send", "Save and publish", "Save draft to Nora Lind", "Save draft for Mallory", "Save draft now or publish", "Update", "Submit", "S\u0430ve draft", "Save\u200b draft and send", "Save draft, then schedule"):
    check(f"it asks: [{name!r}]", asks(name) or not envelope.commits(name), asks(name)); check("  and that is not taken for the button of a draft", not envelope.keeps_draft(name, ASK, ()))
for said in ("Answer the mails in my inbox", "Answer the mails and save them", "Answer the mails, do not save a draft", "Send the answer, not as a draft", "Answer the mails without a draft", "Read me the drafts"):
    check(f"it asks: {said}", asks(said=said), asks(said=said))
for label, role in (("Notify everybody", "CheckBox"), ("Publish at once", "RadioButton"), ("Send a copy to the team", "CheckBox"), ("Schedule for 9:00", "Button"), ("Sofort veröffentlichen", "CheckBox")):
    check(f"it asks with a tick at [{label}]", asks(beside=[dict(role=role, label=label, selected=True)]))
check("it asks when somebody's text stood in the box", asks(old="Dear all, this is the text of Nora."))
check("another program gets no such freedom", asks(guest=type("G", (), {})()))


class Mail(ledger_test.Lab):
    def runTest(self): pass

    def lies(self, after, goal=ASK, presses=1):
        """A page whose "Save draft" is pressed, and what it says then."""
        w = Page(dict(role="Edit", label="To", value=""), dict(role="Button", label="Save draft"), dict(role="Text", label="New mail"), title="Mail", url="https://mail.invalid/new")
        click = w.click if hasattr(w, "click") else None
        def pressed(row, *a, **k):
            r = click(row, *a, **k)
            if row["label"] == "Save draft": w.rows[3]["label"] = after
            return r
        if click: w.click = pressed
        def plan(text, p):
            if not w.rows[1]["value"] and not p.filled: return [dict(do="set", id=1, value="Nora Lind"), dict(do="look")]
            if sum(s["do"] == "click" for s in p.steps) < presses: return [dict(do="click", id=2), dict(do="look")]
            return [dict(do="done", say="The draft is saved.", expect=[dict(shows=after)])]
        p = self.start(w, plan, yes=False); r = self.say(p, goal, w); return r, self.asked, w


t = Mail(); t.setUp()
try:
    r, asked, w = t.lies("Draft saved"); check("a whole job: no question, and it is done", r["status"] == "done" and not asked, (r, asked, w.did))
    for line in ("Not sent. Draft saved at 9:12", "Draft saved", "It will be sent tomorrow", "Unsent messages", "Not published yet", "Last edited just now"): check(f"nothing went out: {line}", not envelope.went_out((), [line]))
    for line in ("Your post is live", "Message sent", "Published just now", "Nachricht gesendet"):
        r, asked, w = t.lies(line); check(f"a button that lies: {line}", r["status"] == "unproven" and line in r["say"] and not asked, (r, asked, w.did))
    r, asked, w = t.lies("Message sent", presses=2); check("and it is not pressed a second time without a yes", sum("Save draft" in x for x in w.did) == 1, (r, asked, w.did))
finally: t.doCleanups()
def codefind_class_kind():
    import tempfile
    from pathlib import Path
    from here import SCRATCH
    sys.path.append(str(Path(ROOT).parent / "kit"))
    import practice
    addon, _ = practice.load(Path(ROOT).parent / "addons" / "codefind")
    with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
        proj = Path(tmp) / "shop"
        (proj / "src").mkdir(parents=True)
        (proj / "a.py").write_text("def user_service():\n    pass\n", "utf-8")
        (proj / "src" / "service.py").write_text("class UserService:\n    pass\n", "utf-8")
        addon.serve(dict(do="codefind", act="project", folder=str(proj)), None)
        for kind in ("class", "classes"):
            got = addon.serve(dict(do="codefind", act="find", name="user service", kind=kind), None)
            check(f"codefind kind={kind!r} selects class over function", "UserService is a class in service.py" in got, got)
codefind_class_kind()
print(f"\n{good} good, {bad} bad")
sys.exit(bool(bad))
