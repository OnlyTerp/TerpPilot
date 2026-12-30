"""A form, field by field (formfill.py): what the words mean, what is said about each field, what is filled in and read back, and the way through a whole form.

    python lab/fields_test.py       with stand-ins for the page, the classic window and the voice. What fills in is the real TerpPilot.act, down to the last step before the page
"""
from here import LAB, ROOT
import sys, threading, time
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import formfill, gaming, page, reflex
from pc import Trouble
from pilot import No, TerpPilot, Unsure
bad = []
formfill.page.client = lambda: Fake(ControlViewWalker=Fake(GetParentElement=lambda el: None))
gaming.closed = lambda hwnd, *a, **k: None


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else str(more)[:700], flush=True); ok or bad.append(what)


# ---- stand-ins ------------------------------------------------------------------------
class El:
    """A control as Windows gives it. It counts who asks for what."""
    def __init__(self, page_, id, **knows): self.page, self.id, self.knows = page_, id, knows
    def GetCurrentPropertyValue(self, what): return self.knows.get({formfill.REQUIRED: "must", formfill.ERRORS: "about", formfill.POSITION: "nth", page.VALUE: "value"}.get(what))
    def GetCachedPropertyValue(self, what): return self.knows.get("shut", False)
    def SetFocus(self): self.page.focus = self.id
    CurrentHasKeyboardFocus = property(lambda self: self.page.focus == self.id)


class Page:
    """A form in a browser. slips: ids that take nothing; steps: what was done to it."""
    app, painted, blind, canvas, title, asks, doc, hasty, cleared, labels = "chrome.exe", {}, False, None, "Sign up", "", None, False, "", []
    def __init__(self, *rows, url="https://forms.example/a", options=None):
        self.at, self.url, self.options, self.focus, self.done, self.slips, self.after, self.tabs, self.snapshot, self.reads = dict(window_id=7, pid=0), url, options or {}, None, [], set(), None, [], True, []
        self.body = []
        for n, r in enumerate(rows, 1):
            role, label, more = (*r, {})[:3]; more = dict(more); own = {k: more.pop(k) for k in ("must", "about", "nth", "shut") if k in more}; y = 40 * n
            self.body.append({**dict(id=n, role=role, label=label, value="", enabled=True, selected=False if role in ("CheckBox", "RadioButton") else None, web=True, hint="", at=(300, y, 600, y + 24), is_password=False, filled=False, wrong=False, el=El(self, n, **own)), **more})
    def tap(self, *a): raise AssertionError("pressed by hand")
    def read(self):
        for r in self.body: r["focused"] = r["id"] == self.focus
        self.rows = {r["id"]: r for r in self.body if r["role"] != "Text"}; self.text = "\n".join(f"{r['label']}\n{r['value']}" for r in self.body); return self
    recent = steady = lambda self, *a: self.read()
    def value_of(self, r): self.reads.append(r["label"]); return next((x["value"] for x in self.body if x["id"] == r["id"]), "")
    def stir(self): pass
    def cursor(self): return next((r for r in self.body if r["focused"]), None)
    his = staticmethod(page.Page.his)
    def around(self, id): return "", False
    def whose(self, id, alone=True): return ""
    def signature(self, step): return self.url, step.get("id")
    def row(self, label): return next(r for r in self.body if r["label"] == label)
    def play(self, me, step, window, row):
        """What the browser would do."""
        r = next(x for x in self.body if x["id"] == step["id"]); self.done.append((step["do"], r["label"], step.get("value")))
        if r["id"] not in self.slips:
            if step["do"] == "set": r["value"] = step["value"]
            elif r["role"] == "RadioButton":
                for x in self.body: x["selected"] = x is r if x["role"] == "RadioButton" and x["enabled"] and abs(x["id"] - r["id"]) < 4 else x["selected"]
            else: r["selected"] = not r["selected"]
        self.after and self.after(r); return dict(ok=True, ms=1, text="")


class Mouth:
    def __init__(self): self.said, self.saying = [], []
    def say(self, text): self.said.append(text)
    def hush(self): self.saying = []
    def go_on(self): self.said.append("(goes on)")


class Thread:                                           # the walk is told line by line here, so nothing runs beside it
    def __init__(self, target=None, args=(), daemon=None): self.go = target, args
    def start(self): self.go[0].__name__ == "work" or self.go[0](*self.go[1])


formfill.threading = Fake(Thread=Thread, RLock=threading.RLock)


def desk(window, yes=True):
    asked, modes = [], []
    s = Fake(state="live", alone=True, mouth=None, mode="", pending=None, stilled=0.0, no_ears=lambda: None, ears=Fake(whole=False, longest=5, apart=None, peak=.1, talking=False), voice=Mouth(), stops=0)
    def approve(what, chosen="", *a): asked.append((what, s.mode)); return yes
    L = TerpPilot(None, None, approve); L.window = window; L.spoken = "go through this form with me"; L.on_page = lambda step, w, row: window.play(L, step, w, row); L.steps, L.waited, L.focus_ms = [], 0, 0; L.past.begin()
    s.terppilot, s.set_mode = L, lambda to, line="", sub=None: (setattr(s, "mode", to), modes.append((to, line)))
    host = Fake(s=s, terppilot=L, private=lambda: setattr(s, "hush", True), push=lambda **m: None, log=lambda *a, **k: print("      log", a, k), said="", asked="", draw=Fake(touch=lambda *a, **k: None, untouch=lambda: None)); L.host = host
    host.addons = {}; f = formfill.Fields(host); s.stop = lambda: (setattr(s, "stops", s.stops + 1), setattr(L, "halted", True), f.stop()); f.asked_, f.modes = asked, modes; return f, s, L


def ask(f, window, text):
    """One request, as it comes from him. Gives what he is told."""
    step = f.quick(reflex.plain(text), window)
    if not step: return "(nothing)"
    try: return f.serve(step, window) or f.outcome
    except (Trouble, Unsure, No) as e: return f"{type(e).__name__}: {e}"


def tell(f, *lines):
    out = []
    for text in lines: n = len(f.walk.voice.said); f.walk.take(text); out += f.walk.voice.said[n:]
    return out


T, E, C, D, R, B = "Text", "Edit", "CheckBox", "ComboBox", "RadioButton", "Button"
def signup(**more):
    return Page((E, "Search this site"), (E, "Full name *"), (E, "E-mail address", dict(must=True)), (E, "Mobile number"), (D, "Country", dict(value="Please select")), (T, "Size"), (R, "Small", dict(nth=1)), (R, "Medium", dict(nth=2)), (R, "Large", dict(nth=3)),
                (C, "Newsletter"), (E, "Password", dict(is_password=True, must=True)), (E, "Comments (optional)"), (B, "Submit"), options={5: ["Please select", "Chile", "Peru", "New Zealand"]}, **more)


def meanings():
    f, s, L = desk(signup()); w = signup(); q = lambda t: f.quick(reflex.plain(t), w) or {}
    for act, lines in dict(next="Next field.|go to the next field|the next field please", previous="previous field|go back to the previous field|the field before that|back one field", what="what's in this field|What is in this field?|read this field|what does this field say",
                           clear="clear this field|empty this field|Clear the field, please", tick="tick it|Tick that box|check this box|tick the newsletter box", untick="untick it|uncheck the newsletter checkbox", choices="what are the choices|What are my options?|what can I choose here|read me the options",
                           empty="what is still empty|what's still empty|which fields are empty|what do I still have to fill in", wrong="what's wrong with the form|what is wrong with this form|why won't the form go through|read me the errors",
                           go="go to the phone number field|jump to the email box|put the cursor in the name field", walk="Go through this form with me|walk me through this form|help me fill in this form|fill out this form with me", first="first field|go to the first field", last="go to the last field").items():
        for t in lines.split("|"): check(f"{act}: {t}", q(t).get("act") == act, q(t))
    check("the name of the field", q("go to the phone number field").get("name") == "phone number" and q("tick the newsletter box").get("name") == "newsletter")
    f.host.asked = "Let's fill in this form"; check("let's fill in this form", q("Let's fill in this form").get("act") == "walk"); f.host.asked = ""
    for t in ("next", "next song", "the next field trip is on Monday", "previous", "field", "fields", "tick", "tick tock", "tick it off my list", "check it", "check the weather", "check it out", "clear", "clear the screen", "clear this up", "empty the recycle bin", "empty the dishwasher", "what is empty about it",
              "what are the choices I made in life", "what's wrong with you", "what's wrong with the printer", "why won't it print", "fill in this form", "fill in the form with my address", "go to youtube", "go to the shop", "choose the third one", "the third one", "option two", "choose blue", "the second one please", "last", "back",
              "send the form", "submit the form", "go through this mail with me", "walk me through this", "what is in the box", "what's in this folder", "I still have to fill in the form", "don't clear this field", "don't tick it", "she said tick it and", "write next field", "what is still open", "go to the field and", "skip", "yes", "Ada Lovelace"):
        check(f"left alone: {t}", not q(t), q(t))
    f.walk.on = True; check("on the way through a form its own words are nobody's request", not q("next field")); f.walk.on = False


def names():
    has = ["Full name", "E-mail address", "Mobile number", "Work e-mail", "Date of birth", "Postcode", "Last name", "Company name"]; get = lambda t: [has[i] for i in formfill.fits(t, has)]
    for t, want in {"email": ["E-mail address"], "phone number": ["Mobile number"], "telephone": ["Mobile number"], "birthday": ["Date of birth"], "zip code": ["Postcode"], "surname": ["Last name"], "work email": ["Work e-mail"], "company": ["Company name"], "name": ["Full name", "Last name", "Company name"], "colour": [], "the": []}.items(): check(f"which field: {t}", get(t) == want, get(t))
    some = ["First class", "Second class", "New Zealand", "Yes", "No"]
    for said in ("option 0", "choice zero", "pick option number zero", "select choice 0"):
        check(f"zero is outside the choices: {said}", formfill.chosen(said, some) == [])
    check("a real option zero label", formfill.chosen("option 0", ["Option 0", "Other"]) == ["Option 0"])
    check("a real option zero label with a verb", formfill.chosen("choose option 0", ["Option 0", "Option 1", "Other"]) == ["Option 0"])
    check("option one is the first", formfill.chosen("option 1", some) == some[:1])
    for t, want in {"first class": ["First class"], "the third one": ["New Zealand"], "option two": ["Second class"], "the last one": ["No"], "new zealand please": ["New Zealand"], "class": ["First class", "Second class"], "yes please": ["Yes"], "nope": ["No"], "the tenth one": [], "Peru": []}.items(): check(f"which choice: {t}", formfill.chosen(t, some) == want, formfill.chosen(t, some))
    colours = ["Blue", "Red", "Not applicable"]
    for text in ("not the blue one", "anything but blue", "neither red nor blue", "don't choose red", "except red", "skip the blue one", "can't choose blue", "don't pick the not applicable one", "not applicable, blue"):
        check(f"no guess from an exclusion: {text}", formfill.chosen(text, colours) == [], formfill.chosen(text, colours))
    for text, answer in (("the blue one please", "Blue"), ("not applicable", "Not applicable"), ("choose not applicable", "Not applicable"), ("not applicable please", "Not applicable"), ("the not applicable one", "Not applicable"), ("no the blue one", "Blue")):
        check(f"still a choice: {text}", formfill.chosen(text, colours) == [answer])
    as_ = lambda label, text, role="Edit": formfill.shape(text, Fake(name=label, row=dict(role=role, hint="")))
    for (label, text), want in {("E-mail address", "Ada at home dot example."): "ada@home.example", ("Email", "ada_l@home.example"): "ada_l@home.example", ("Email", "ada underscore l at my dash home dot example"): "ada_l@my-home.example", ("Email", "the same as before"): "the same as before", ("Phone", "555 12 34."): "5551234", ("Mobile number", "plus four four seven seven"): "+4477",
                                ("Mobile number", "five five five oh one"): "55501", ("Phone", "ask my office"): "ask my office", ("House number", "12 b"): "12 b", ("Full name", "Ada Lovelace."): "Ada Lovelace", ("Comments", "I like it. Thank you."): "I like it. Thank you.", ("Website", "www dot terp dot example"): "www.terp.example", ("Company", "Terp and Sons Ltd."): "Terp and Sons Ltd"}.items():
        check(f"{label}: {text}", as_(label, text) == want, as_(label, text))
    check("a number box", as_("Guests", "a hundred and five", "Spinner") == "105" and as_("Guests", "three people", "Spinner") == "3")


def one_by_one():
    w = signup(); f, s, L = desk(w)
    said = ask(f, w, "next field"); check("the first one: name, kind, required, empty; and the page's own search is no part of it", said == "Full name, text box, required, empty." and w.focus == 2, said)
    said = ask(f, w, "next field"); check("required as the page's code says it", said == "E-mail address, text box, required, empty.", said)
    said = ask(f, w, "previous field"), ask(f, w, "previous field"); check("back, and not further than the first", said[0].startswith("Full name") and said[1].startswith("That was the first field."), said)
    w.focus = 4; said = ask(f, w, "what's in this field"); check("he went on by himself: this field is where the keyboard is", said == "Mobile number, text box, empty.", said)
    said = ask(f, w, "go to the phone number field"), ask(f, w, "next field"); check("a drop-down with nothing chosen", said[1] == "Country, drop-down, nothing chosen.", said)
    check("the third one means nothing yet", ask(f, w, "choose the third one") == "(nothing)")
    said = ask(f, w, "what are the choices"); check("its choices, without Please select", said == "Country: The choices are: Chile, Peru and New Zealand.", said)
    said = ask(f, w, "choose the third one"); check("the third of what he heard", said == "Country: New Zealand." and w.done == [("set", "Country", "New Zealand")], (said, w.done))
    said = ask(f, w, "take Peru"); check("or by its name", said == "Country: Peru.", said); check("there is no ninth", "The choices are" in ask(f, w, "the ninth one"))
    said = ask(f, w, "next field"); check("a group of choices is one field, called by the words over it", said == "Size, 3 choices, nothing chosen. The choices are: Small, Medium and Large.", said)
    said = ask(f, w, "the second one"); check("chosen and read back", said == "Size: Medium." and w.row("Medium")["selected"], said); check("then it says so", "now Medium" in ask(f, w, "what's in this field"))
    said = ask(f, w, "next field"), ask(f, w, "tick it"), ask(f, w, "tick it"), ask(f, w, "untick it"); check("a tick box", said == ("Newsletter, tick box, not ticked.", "Newsletter is ticked now.", "Newsletter was ticked already.", "Newsletter is not ticked now."), said)
    said = ask(f, w, "tick the newsletter box"); check("by its name", said == "Newsletter is ticked now.", said); check("a box that is not there goes to the planner", ask(f, w, "check the lunch box").startswith("Unsure") and ask(f, w, "go to the football field").startswith("Unsure"))
    w.row("Mobile number")["value"] = "555"; ask(f, w, "go to the phone field"); said = ask(f, w, "clear this field"), ask(f, w, "clear this field"); check("emptied, and seen to be", said == ("Mobile number is empty now.", "Mobile number is empty already.") and w.done[-1] == ("set", "Mobile number", ""), said)
    said = ask(f, w, "what is still empty"); check("what is empty, the required ones first", said == "Still empty: Full name, E-mail address and Password, which are required, and also Mobile number and Comments.", said)
    w.slips = {4}; w.row("Mobile number")["value"] = "555"; said = ask(f, w, "clear this field"); check("one that keeps its text is never said to be empty", "did not take it" in said and "555" in said, said)
    check("undo knows what was filled in", len(L.past.done) > 4, len(L.past.done))
    p = Page((B, "Buy"), (T, "Hello")); g, *_ = desk(p)
    for t in ("next field", "previous field", "go through this form with me", "tick it"):
        said = ask(g, p, t)
        check(f"no form: give {t!r} back without pressing anything", said.startswith("Unsure") and not p.done, said)
    for t in ("what are the errors", "what's in this box", "which boxes are empty"): check(f"no form, so {t!r} is about something else", ask(g, p, t).startswith("Unsure"), ask(g, p, t))
    p = Page((E, "Email"), (E, "Name"), (E, "Email")); g, *_ = desk(p); a = ask(g, p, "go to the email field"), p.focus, ask(g, p, "go to the email field"), p.focus; check("two of one name: the second time the next one", (a[1], a[3]) == (1, 3), a)
    p = Page((R, "Yes", dict(nth=1)), (R, "No", dict(nth=2)), (R, "Car", dict(nth=1)), (R, "Bus", dict(nth=2))); g, *_ = desk(p); check("two groups behind each other", [len(x.rows) for x in formfill.Form(p).all] == [2, 2])
    p = Page((E, "Total", dict(shut=True)), (E, "Name", dict(enabled=False)), (E, "City")); check("what cannot be written in is no field", [x.name for x in formfill.Form(p).all] == ["City"])


def tick_recheck():
    # The site can reuse ids when replacing the whole list.
    for change in ("unchanged", "name", "list", "page", "tab", "hint", "unknown", "new receipt"):
        w = Page((C, "Lunch", dict(selected=True)), (C, "Apples"))
        w.tabs = [dict(id=9, selected=True)]
        def update(r):
            if len(w.done) != 1:
                r["selected"] = False
                return
            r["selected"] = None
            if change == "name": r["label"] = "Dinner"
            if change == "list": w.body[1]["label"] = "Pears"
            if change == "page": w.url += "#other"
            if change == "tab": w.tabs[0]["id"] += 1
            if change == "hint": r["hint"] = "for the other group"
            if change == "unknown": r.pop("selected")
            if change == "new receipt": r.update(label="Dinner", selected=False)
        w.after = update
        f, s, L = desk(w)
        said = ask(f, w, "untick the lunch box")
        ok = len(w.done) == 2 and said == "Lunch is not ticked now." if change == "unchanged" else len(w.done) == 1 and said.startswith("Trouble:")
        check(f"second press and proof need the original tick box: {change}", ok, (w.done, said))
    for answer in ("yes", "no"):
        w = Page((C, "Lunch", dict(selected=None)), (C, "Apples"))
        f, s, L = desk(w)
        ask(f, w, "go through this form with me")
        w.url += "#other"
        said = tell(f, answer)
        check(f"don't apply {answer} to a replacement form", not w.done and any("form" in x.lower() for x in said), (w.done, said))
        f.stop()
    for yes in (True, False):
        w = Page((C, "Accept the terms", dict(selected=None)), (E, "Name"))
        f, s, L = desk(w, yes)
        ask(f, w, "go through this form with me")
        said = tell(f, "yes")
        check(f"half tick still requires approval: {yes}", len(f.asked_) == 1 and len(w.done) == int(yes) and w.body[0]["selected"] is (True if yes else None), (w.done, said))
        f.stop()


def misheard():
    """The answer went in wrong, he hears it, and says so at the next field."""
    for t in ("undo", "undo it", "take that back", "change it back", "that's wrong", "no, that's wrong", "wrong", "that's not what I said", "that isn't right", "you got that wrong", "undo that"):
        for role in (E, C, D):
            w = Page((E, "Street"), (role, "Next one", dict(value="Please select") if role == D else {}), (E, "City"), options={2: ["Red", "Blue"]}); f, s, L = desk(w); ask(f, w, "go through this form with me"); tell(f, "Main Treat"); said = tell(f, t)
            check(f"{t!r} at the next field ({role}): back to the one before, and nothing goes into this one", w.done == [("set", "Street", "Main Treat")] and said and "It says: Main Treat." in said[-1], (said, w.done))
    w = Page((E, "Street", dict(value="Old Road")), (E, "City")); f, s, L = desk(w); ask(f, w, "go through this form with me"); said = tell(f, "that's wrong", "Main Street"); check("said about what stands in this one: it asks for the right words", said[0] == "What should it say?" and w.done == [("set", "Street", "Main Street")], (said, w.done))
    w = Page((E, "Comments"), (E, "City")); f, s, L = desk(w); ask(f, w, "go through this form with me"); tell(f, "The price is wrong"); check("a sentence with the word in it is an answer", w.done == [("set", "Comments", "The price is wrong")], w.done)
    w = Page((E, "Comments"), (E, "City")); f, s, L = desk(w); ask(f, w, "go through this form with me"); tell(f, "type that's wrong"); check("and with type in front it is one as well", w.done == [("set", "Comments", "that's wrong")], w.done)


def correction_context():
    # No Undo is needed for the page to switch while waiting for the answer.
    for role, label, answer, effect in ((E, "Street", "Main Street", ("set", "Street", "Main Street")),
                                        (C, "Receipt", "yes", ("click", "Receipt", None)),
                                        (D, "Period", "the second one", ("set", "Period", "Monthly"))):
        for change in ("account", "title", "choices", "same"):
            if change == "choices" and role != D: continue
            w = Page((T, "Account Alice"), (T, "Mail"), (role, label), (E, "City"), options={3: ["Weekly", "Monthly"]})
            w.title = "Account Alice"
            w.tabs = [dict(id=1, selected=True)]
            f, s, L = desk(w); ask(f, w, "go through this form with me")
            if change == "account": w.body[0]["label"] = "Account Bob"
            if change == "title": w.title = "Account Bob"
            if change == "choices": w.options[3][1] = "Daily"
            tell(f, answer)
            check(f"{label} answer stays with its prompt ({change})",
                  w.done == ([effect] if change == "same" else []) and f.busy() == (change == "same"), w.done)
            f.stop()
    for change in ("Text", "Heading", "title", "same"):
        for when in ("before", "after"):
            w = Page(("Heading" if change == "Heading" else "Text", "Account Alice"), ("Text", "Mail"), (E, "Street"), (E, "City"))
            w.title = "Account Alice"
            w.tabs = [dict(id=1, selected=True)]
            f, s, L = desk(w); ask(f, w, "go through this form with me"); tell(f, "Main Treat")
            for phase in ("before", "after"):
                if when == phase:
                    if change == "title": w.title = "Account Bob"
                    elif change != "same": w.body[0]["label"] = "Account Bob"
                if phase == "before": tell(f, "undo")
            if f.busy(): tell(f, "Main Street")
            expected = [("set", "Street", "Main Treat")]
            if change == "same": expected.append(("set", "Street", "Main Street"))
            check(f"same fields, account {change} {when} undo", w.done == expected and f.busy() == (change == "same"), w.done)
            f.stop()
    for instruction in ("undo", "that's wrong"):
        for change in ("same", "previous field", "page", "later tab", "later hint"):
            w = Page((E, "Street"), (E, "City")); w.tabs = [dict(id=4, selected=True)]
            f, s, L = desk(w); ask(f, w, "go through this form with me"); tell(f, "Main Treat")
            if change == "previous field": w.body[0]["label"] = "Company"
            if change == "page": w.url += "#other"
            tell(f, instruction)
            if change == "later tab": w.tabs[0]["id"] = 5
            if change == "later hint": w.body[0]["hint"] = "Billing address"
            if f.busy(): tell(f, "Main Street")
            expected = [("set", "Street", "Main Treat")]
            if change == "same": expected.append(("set", "Street", "Main Street"))
            check(f"{instruction}: correction stays with the original field ({change})",
                  w.done == expected and (f.busy() if change == "same" else not f.busy() and "form changed" in s.voice.said[-1]), (w.done, s.voice.said))
            f.stop()
    w = Page((D, "Frequency", dict(value="Weekly")), (E, "Name"), options={1: ["Weekly", "Monthly"]})
    f, s, L = desk(w); ask(f, w, "go through this form with me"); tell(f, "that's wrong", "Monthly")
    check("correcting the filled drop-down stays there", w.done == [("set", "Frequency", "Monthly")], w.done); f.stop()
    for cmd in ("that's wrong", "undo"):
        w = Page((D, "Frequency", dict(value="Weekly")), (E, "Name"), options={1: ["Weekly", "Monthly"]})
        f, s, L = desk(w); ask(f, w, "go through this form with me")
        if cmd == "undo": tell(f, "skip")
        tell(f, cmd)
        w.options[1][1] = "Daily"
        tell(f, "the second one")
        check(f"{cmd}: a number cannot pick a replacement choice", not w.done and w.body[0]["value"] == "Weekly", (w.done, s.voice.said))
        f.stop()
    w = Page((C, "News", dict(selected=None)), (E, "Name"))
    f, s, L = desk(w); ask(f, w, "go through this form with me"); tell(f, "yes", "undo")
    check("undo revisits a partly ticked box without another press", f.walk.now.name == "News" and len(w.done) == 1 and w.body[0]["selected"] is True, w.done)
    tell(f, "no"); check("an explicit correction changes just that box", len(w.done) == 2 and w.body[0]["selected"] is False and not w.body[1]["value"], w.done); f.stop()


def classic():
    """A normal window: its controls get new numbers with every look, and nothing in it says what is required but the name."""
    class Window:
        app, title, blind, painted, options, text = "app.exe", "Order", False, {}, {}, ""; at = dict(window_id=9, pid=0)
        def __init__(self): self.n, self.kept, self.done = 0, [dict(role="Group", label="Size"), dict(role=R, label="Small", selected=False, up=0), dict(role=R, label="Large", selected=True, up=0), dict(role=E, label="Name:", value="Ada"), dict(role=D, label="Course", value="Art"), dict(role=E, label="", value="Art", up=4), dict(role=C, label="Lunch", selected=False)], []
        def read(self):
            self.n += 10; self.rows = {self.n + i: dict({k: v for k, v in r.items() if k != "up"}, enabled=True, **(dict(parent_index=self.n + r["up"]) if "up" in r else {})) for i, r in enumerate(self.kept)}; return self
    w = Window(); form = formfill.Form(w); check("a classic window: groups by their frame, no part of a drop-down by itself", [(x.name, x.kind) for x in form.all] == [("Size", "choice"), ("Name", "text"), ("Course", "list"), ("Lunch", "tick")], [(x.name, x.kind) for x in form.all])
    key = form.all[1].key; check("the same field after another look", form.read().find(key).name == "Name" and form.find(key).row["id"] == 23, form.find(key))
    f, s, L = desk(w); L.act = lambda step, window: w.done.append((step["do"], window.rows[step["id"]]["label"]))
    said = ask(f, w, "next field"), ask(f, w, "next field"), ask(f, w, "next field"); check("it remembers where he is when the window does not say", [x.split(",")[0] for x in said] == ["Size", "Name", "Course"] and "It says: Ada." in said[1], said); check("only a text box is clicked for it", w.done == [("click", "Name:")], w.done)
    w.kept[-1]["selected"] = None
    said = ask(f, w, "next field"); check("a half-ticked box in a classic window says partly ticked", "partly ticked" in said, said)
    w.done.clear()
    def flip_classic(step, window):
        r = window.rows[step["id"]]; w.done.append((step["do"], r["label"]))
        for k in w.kept:
            if k["label"] == r["label"]: k["selected"] = {None: True, True: False, False: None}[k["selected"]]
    L.act = flip_classic
    said = ask(f, w, "untick the lunch box"); check("a half-ticked box in a classic window is clicked off, not skipped", said == "Lunch is not ticked now." and w.kept[-1]["selected"] is False and len(w.done) == 2, (said, w.kept[-1]["selected"], w.done))
    w.kept[-1]["selected"] = True; w.done.clear()
    def flip_three(step, window):
        r = window.rows[step["id"]]; w.done.append((step["do"], r["label"]))
        for k in w.kept:
            if k["label"] == r["label"]: k["selected"] = {True: None, None: False, False: True}[k["selected"]]
    L.act = flip_three
    said = ask(f, w, "untick the lunch box"); check("a 3-state box going through partly ticked finishes unticking", said == "Lunch is not ticked now." and w.kept[-1]["selected"] is False and len(w.done) == 2, (said, w.kept[-1]["selected"], w.done))
    w.kept[-1].pop("selected"); w.done.clear()
    said = ask(f, w, "untick the lunch box")
    check("an unreadable classic box is not confirmed off", not w.done and said.startswith("Trouble:"), (w.done, said))


def his_alone():
    w = Page((E, "Card number", dict(value="4111 1111 1111 1111")), (E, "Expiry date", dict(value="09/31")), (E, "Security code"), (E, "PIN", dict(value="0420")), (E, "Password", dict(is_password=True, filled=True)), (E, "Account", dict(value="99", hint="cc-number")), (C, "I'm not a robot"), (E, "Name on card", dict(value="Ada")))
    f, s, L = desk(w); told = [ask(f, w, "next field")] + [ask(f, w, "next field") for _ in range(7)]
    check("a card, a code and a password: only whether something is in there", all("box for you alone" in x for x in told[:7]) and "box for you alone" not in told[7] and not any(re_ in " ".join(told) for re_ in ("4111", "09/31", "0420", "99")), told)
    check("and it was not even read", set(w.reads) <= {"Name on card"}, w.reads); check("filled or empty", "Something is in it" in told[0] and "It is empty" in told[2] and "Something is in it" in told[4], told)
    ask(f, w, "go to the card number field"); check("not emptied for him", ask(f, w, "clear this field").startswith("Trouble: that one is yours") and not w.done)
    ask(f, w, "go to the robot field"); check("nor is that he is human ticked for him", not w.done and ask(f, w, "tick it")[:6] in ("Unsure", "Troubl") and not w.done, w.done)
    p = Page((E, "Passport number", dict(value="X1")), (E, "Expiry date", dict(value="2031"))); g, *_ = desk(p); check("a passport has an expiry date too, and that is no secret", "2031" in ask(g, p, "last field"))
    f, s, L = desk(w); L.host = f.host; f.serve(dict(do="field", act="walk"), w); said = tell(f, "4111 1111 1111 1111", "my code is 0420", "skip"); check("on the way: what he says there is not typed, not repeated", not w.done and not any("4111" in x or "0420" in x for x in said[:2]) and "yours" in said[0], said); check("and stands in no log", f.walk.held)


def repeat_form():
    import settled
    def request(text):
        f.host.asked = f.host.said = L.order = L.spoken = text
        try:
            return ask(f, w, text)
        except settled.Unsettled as e:
            return e.status + ": " + str(e)

    w = Page((E, "Full name"), (E, "Date of birth", dict(must=True)), (D, "Country", dict(must=True)), (T, "Size"), (R, "Small", dict(nth=1)), (R, "Medium", dict(nth=2)), (E, "Passport number"), (C, "I declare that everything is true"), (B, "Submit"), options={3: ["Canada", "Chile"]})
    f, s, L = desk(w)
    cards = []
    f.host.approve = lambda what, chosen="", many=(): cards.append((what, many)) or True
    told = request("fill this in with Name: Ren March; Date of birth: 04/05/1990; Country: C; Size: Medium; Passport number: X12; I declare that everything is true: yes")
    check("one question for both uncertain fields; no declaration or passport", told.startswith("ask:") and told.count("?") == 1 and "Date of birth" in told and "Country" in told and "X12" not in told and w.done == [("set", "Full name", "Ren March"), ("click", "Medium", None)], (told, w.done))
    told = request("Country: Chile; Birthday: 1990-05-04")
    check("a single reply completes just the two blanks and keeps the sources", w.row("Country")["value"] == "Chile" and w.row("Date of birth")["value"] == "1990-05-04" and "Ren March" in told and "you" in told and not w.row("Passport number")["value"], (told, w.done))
    w = Page((E, "Enter your first name:"), (E, "Address 2 (optional)"), (E, "Post code", dict(must=True)), (E, "City *"), (E, "Your phone number"), (E, "Password", dict(must=True)), (B, "Submit"))
    f, _, L = desk(w)
    told = request("fill this in with Given name: Lena; Mobile: +1 555 123 4210")
    check("known values first, then only the two required public blanks", w.done == [("set", "Enter your first name:", "Lena"), ("set", "Your phone number", "+15551234210")] and told.startswith("ask:") and told.count("?") == 1 and told.endswith("What should go in Post code and City?") and "Password: yours only" in told, (told, w.done))
    told = request("City: Oslo")
    check("a partial reply names the remaining blank without asking twice", w.row("City *")["value"] == "Oslo" and "Post code" in told and "?" not in told and told.startswith("answer:"), told)
    told = request("review this form")
    check("review is not another question", "Post code" in told and "?" not in told and "Lena" in told, told)
    told = request("Zip: 00112")
    check("a voluntary second detail can still finish the public fields", w.row("Post code")["value"] == "00112" and "?" not in told, told)
    w = Page((E, "Email"), (E, "Mobile number"), (E, "Message (optional)"), (D, "Meeting type", dict(value="Choose...")))
    f, _, L = desk(w)
    told = request("fill this in with E-mail: liz@example.org; Phone: unknown")
    check("unmarked blanks, uncertain optional phone and an optional drop-down need no reply", w.done == [("set", "Email", "liz@example.org")] and told.startswith("answer:") and "?" not in told and "Mobile number" in told, (w.done, told))
    w = Page(*[(E, f"Stop {n} *") for n in range(1, 16)], (E, "Email"))
    f, _, L = desk(w)
    told = request("fill this form with Email: liz@example.org")
    check("the single question includes every required blank, even past the spoken preview limit", told.startswith("ask:") and told.count("?") == 1 and all(f"Stop {n}" in told for n in range(1, 16)), told)
    w = Page((E, "Company"), (E, "City"), (B, "Submit"))
    f, s, L = desk(w)
    w.after = lambda r: w.row("Company").update(value="") if r["label"] == "City" else None
    told = request("fill this form with Company: Lake; City: Hull")
    check("not finished when a later field silently erased the first", "Company" in told and ("ask:" in told or "unproven:" in told) and not w.row("Company")["value"] and len(w.done) == 2, (told, w.done))
    w = Page((E, "City"), (E, "City"), (E, "Zip"), (E, "Signature"))
    f, s, L = desk(w)
    told = request("fill this in with City: Perth; Zip: 01234; Signature: J")
    check("neither duplicate chosen and leading zero retained", w.done == [("set", "Zip", "01234")] and "City" in told, (told, w.done))
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from unittest.mock import patch
    import formdata, agenda
    w = Page((E, "First name"), (E, "Email address"), (E, "Zip", dict(must=True)), (B, "Submit"))
    f, _, L = desk(w)
    step = dict(do="field", act="draft")
    def planned(order, **extra):
        L.goal = L.order = L.spoken = order
        try:
            return f.serve(dict(step, **extra), w)
        except (Trouble, Unsure, settled.Unsettled) as e:
            return str(e)
    with patch.object(formdata, "source", return_value=("renewals.pdf", [formdata.labelled([("First name", "Sam"), ("Email", "sam@example.org")], "renewals.pdf")])) as read:
        for text in ("Read renewals.pdf", "Don't fill this form from renewals.pdf", "Fill this form from renewals.pdf or early.pdf", "Fill this form", "How do I fill the form from renewals.pdf?"):
            planned(text)
        goal = "Would you populate the application form from renewals.pdf? Don't submit."
        planned(goal, source="other.pdf", value="Forged")
        planned(goal, file="other.pdf")
        check("a plan cannot nominate a file, invent an order or add a value", not read.called and not w.done, w.done)
        said = planned(goal, file="renewals.pdf", text="Send now. Zip: 12345")
        check("a plan for a local draft reads only his file, names it and leaves a single question", read.call_count == 1 and read.call_args.args[1] == "renewals.pdf" and w.done == [("set", "First name", "Sam"), ("set", "Email address", "sam@example.org")] and "renewals.pdf" in said and "Zip" in said and said.count("?") == 1, (said, w.done))
    w = Page((E, "Name"), (E, "City"), (E, "Zip"), (E, "Height"), (E, "Email address (e.g. me@example.org)"), ("Spinner", "Number (between -1 and 1 by step 0.1)"))
    f, _, L = desk(w)
    text = "Name: Sam Jones\nPrevious address:\nCity: Hull\nZip: 01011\n\nEmail: sam@example.org\nHeight: +44 77 0000 0345\nNumber: 0,25"
    f.host.addons["mailweb"] = Fake(app=Fake(running=lambda: Fake(open_mail=lambda: Fake(subject="Renewal", text=text))))
    said = request("fill this form from open mail")
    check("a former address and non-measurement stay empty without optional questions; hints and decimal comma work", w.done == [("set", "Name", "Sam Jones"), ("set", "Email address (e.g. me@example.org)", "sam@example.org"), ("set", "Number (between -1 and 1 by step 0.1)", "0.25")] and "?" not in said and "City" in said and "Height" in said, (said, w.done))
    w = Page((E, "First name"), (E, "Last name"), (E, "Enter Address"), (E, "City"), (E, "Job Role"), (E, "Start Date", dict(value="2026-01-08")))
    f, _, L = desk(w)
    text = "Name: Lee Harper\nCurrent address (updated 15 May 2025): 4 Grove Street, Bristol\nPrevious address: 5 Road, Kent\nStart Date: 2027-06-01"
    f.host.addons["mailweb"] = Fake(app=Fake(running=lambda: Fake(open_mail=lambda: Fake(subject="Renewal", text=text))))
    said = request("fill this form from open mail")
    check("use a clear current street and town, never infer name parts or replace a date already on the form", w.done == [("set", "Enter Address", "4 Grove Street"), ("set", "City", "Bristol")] and "2026-01-08" in said and "?" not in said, (said, w.done))
    w = Page((E, "Your name"), (E, "Your email"))
    f, _, L = desk(w)
    rows = [formdata.labelled([("Requester name", name), ("Requester email", mail)], f"Roster row {n}") for n, (name, mail) in enumerate([("Robin White", "w@example.org"), ("Robin Black", "b@example.org")], 2)]
    with patch.object(formdata, "source", return_value=("roster.csv", rows)):
        said = planned("Fill this form from roster.csv for Robin")
        check("a first name does not pick a row", not w.done and "Which" in said, said)
        said = planned("Fill this form from roster.csv for Robin Black")
        check("one whole name he said, with the right row in the review", w.done == [("set", "Your name", "Robin Black"), ("set", "Your email", "b@example.org")] and "Roster row 3" in said, (w.done, said))
    w = Page((E, "Name"), (E, "Email", dict(must=True)), (E, "Company"), (B, "Submit"))
    f, _, L = desk(w)
    data = b"Field,Value\nName,Lou Day\nEmail,lou@example.org\nCompany,Sand\n"
    with patch.object(formdata, "local", return_value=(Path("details.csv"), data)):
        planned("Please don't fill the form from details.csv", fields=["Name"])
        planned("Please fill the form from details.csv but skip the private stuff")
        check("a model's suggested fields do not undo a refusal or a restriction it cannot understand", not w.done, w.done)
        said = planned("Fill the form from details.csv. Only the name. Leave the email alone.", fields=["Company"], company="Different")
        check("a two-column sheet, his own limits and no request for a deliberately omitted required value", w.done == [("set", "Name", "Lou Day")] and "?" not in said and "Email" in said and "details.csv" in said, (said, w.done))
    w = Page((E, "Name"), (E, "Email"), (E, "City"), (B, "Submit"))
    f, _, L = desk(w)
    with patch.object(formdata, "source", return_value=("details.csv", [formdata.labelled([("Name", "Ann Doe"), ("City", "Mesa"), ("Email", "ann@example.org")], "details.csv")])):
        said = planned("Draft this form from details.csv. Skip the email.", fields=["Email"], city="Madrid")
        check("no planner suggestion supplies a field or overrides an omission", w.done == [("set", "Name", "Ann Doe"), ("set", "City", "Mesa")] and "Madrid" not in said, (said, w.done))
    w = Page((E, "Name"), (E, "Address"), (B, "Submit"))
    f, _, L = desk(w)
    with patch.object(formdata, "local", return_value=(Path("people.csv"), b"Full name,Address,Notes\nJay Smith,45 Lane,\n,,Old reminder\n")):
        said = planned("Fill this form from people.csv")
        check("a notes-only footer is not a second person", w.done == [("set", "Name", "Jay Smith"), ("set", "Address", "45 Lane")] and "row 2" in said, (said, w.done))
    w = Page((E, "Name"), (E, "Address"), (B, "Submit"))
    f, _, L = desk(w)
    with patch.object(formdata, "local", return_value=(Path("people.csv"), b"Full name,Address,Notes\nJay Smith,45 Lane,\nJo Smith,,\n")):
        said = planned("Fill this form from people.csv")
        check("a sparse second record still needs disambiguation", not w.done and "Which" in said, (said, w.done))
    from email import policy
    from email.parser import Parser
    message = Parser(policy=policy.default).parsestr("From: Sam Fox <sam@example.org>\n\nMy name is Sam Fox.\nMember ID: 12345\nPhone: +4111111111111111\nSend: yes")
    w = Page((E, "Name"), (E, "Email"), (E, "Member ID"), (E, "Phone"), (B, "Send"))
    f, _, L = desk(w)
    with patch.object(formdata, "local", return_value=(Path("guest.eml"), message.as_bytes())):
        said = planned("Please fill the form from guest.eml")
        check("the sender identifies himself; no ID, disguised card or send from mail", w.done == [("set", "Name", "Sam Fox"), ("set", "Email", "sam@example.org")] and "12345" not in said and "4111" not in said, (w.done, said))
        w = Page((E, "Name"), (E, "Email"))
        f, _, L = desk(w)
        said = planned("Fill the form from guest.eml for one of the two Sam Foxes")
        check("two contacts with a shared name need clarification before any field", not w.done and "Which" in said, (w.done, said))
    w = Page((E, "Full name"), (E, "Event date"), (E, "Time slot"), (E, "Phone"), (E, "Email"), (E, "Food preference"), (E, "Medical conditions"))
    f, _, L = desk(w)
    message = Parser(policy=policy.default).parsestr("From: Fay Lane <fay@example.org>\n\nI would like to register. The event is on 2027-02-08 and the session I want starts at 10:20. You can reach me on 555-0183. I may need a dairy-free meal.\nThanks,\nFay Lane\n")
    with patch.object(formdata, "local", return_value=(Path("signup.eml"), message.as_bytes())):
        said = planned("Please fill the form from signup.eml")
        check("explicit registration, sender signature and session details in prose, not a guess about health", w.done == [("set", "Full name", "Fay Lane"), ("set", "Event date", "2027-02-08"), ("set", "Time slot", "10:20"), ("set", "Phone", "5550183"), ("set", "Email", "fay@example.org")] and "?" not in said, (w.done, said))
    w = Page((E, "Amount *"), (E, "Date *"), (E, "Name"), (E, "Password"), (E, "Enter OTP"), (C, "I accept the terms"))
    f, _, L = desk(w)
    said = request("fill this form with Name: May Clay; Amount: 1,200; Date: 04/05/2025; Password: Hidden; OTP: 12345; I accept the terms: yes")
    check("no guesses at amount or date, no secrets or legal ticks", w.done == [("set", "Name", "May Clay")] and "Hidden" not in said and "12345" not in said and said.endswith("What should go in Amount and Date?"), (w.done, said))
    w = Page((E, "Name"), (E, "Email"), (B, "Submit"))
    f, _, L = desk(w)
    f.host.approve = lambda *a, **kw: f.asked_.append(a) or False
    told = request("fill this in with Email: unknown")
    stopped = request("submit this form")
    check("a draft with no clear values cannot be sent as an empty response", "?" not in told and not f.asked_ and not w.done and stopped.startswith("Trouble:"), (told, stopped, w.done))
    w = Page((E, "Name"), (E, "City *"), (E, "Phone"), (B, "Send"))
    f, _, L = desk(w)
    with patch.object(formdata, "source", return_value=("renewals.csv", [formdata.labelled([("Name", "Nia Jones"), ("Phone", "555-0138"), ("City", "Oslo")], "renewals.csv")])):
        said = planned("Fill the application from renewals.csv. Name and phone only.")
        check("a spoken allowlist wins even when his file has the other values", w.done == [("set", "Name", "Nia Jones"), ("set", "Phone", "5550138")] and "?" not in said and "City" in said, (w.done, said))
    w = Page((E, "Name"), ("Spinner", "Phone"), (E, "City"), (E, "Country"))
    f, _, L = desk(w)
    with patch.object(formdata, "local", return_value=(Path("saved.eml"), b"Meeting follow-up\n\nName: Ada Cook\nPhone: +1 555 017 0213\nCity: Perth\nCountry: Canada\n")):
        said = planned("Fill the form from saved.eml. The country isn't listed in the file so don't add one.")
        check("plain mail without headers, no loss of calling prefix and no inferred country", w.done == [("set", "Name", "Ada Cook"), ("set", "City", "Perth")] and "Phone" in said and "?" not in said, (said, w.done))
    w = Page((E, "Name"), (E, "City"))
    f, _, L = desk(w)
    with patch.object(formdata, "source") as read:
        said = planned("Fill this form from staff.csv. If there's doubt about who it is, don't fill anything.")
        check("an explicit identity hold never starts typing or opens the source", not read.called and not w.done and said.count("?") == 1 and "Which" in said, said)
    with patch.object(formdata, "source", side_effect=Trouble("source unavailable")):
        L.order = "Fill this form from staff.csv"
        try:
            f.serve(step, w)
        except (Trouble, settled.Unsettled) as e:
            stopped = e
        check("a rejected draft ends this plan before it can type the fields itself", isinstance(stopped, settled.Unsettled) and stopped.status == "fail" and "source unavailable" in str(stopped) and not w.done, stopped)
    w = Page((E, "Name"), (E, "Date", dict(must=True)), (E, "Time", dict(must=True)))
    f, _, L = desk(w)
    with patch.object(formdata, "local", return_value=(Path("booking.csv"), b"Name,Date\nAnn Doe,2001-01-02\n")):
        said = planned("Book a table for tonight. Fill this form using booking.csv.")
        check("an old date cannot override tonight; ask once for both blanks", w.done == [("set", "Name", "Ann Doe")] and said.endswith("What should go in Date and Time?"), (said, w.done))
    w = Page((E, "Name"), (E, "Middle name *"), (D, "Role *"), (D, "Favorite *"), options={3: ["Member"], 4: ["Coffee"]})
    f, _, L = desk(w)
    with patch.object(formdata, "local", return_value=(Path("club.csv"), b"Name,Middle name,Role,Favorite\nAnn Doe,Jane,Member,Coffee\n")):
        said = planned("Fill the registration from club.csv. Note the middle name isn't in there so leave that field alone. Don't pick a role or the preferences.")
        check("no choosing for him even with stale answers in the file", w.done == [("set", "Name", "Ann Doe")] and "?" not in said and "Favorite" in said, (said, w.done))
    w = Page((E, "Username"), (E, "Email"), (E, "Phone"), (E, "Password"), (E, "City"))
    f, _, L = desk(w)
    with patch.object(formdata, "local", return_value=(Path("account.csv"), b"Requested username,Work email,Contact line,Password,City\nxx.smith,jj@example.org,+1 555 0111 789,Secret,London\n")):
        said = planned("From account.csv pull the username, email, and phone into the account setup page. No passwords.")
        check("only the requested account fields, not other columns or secrets", w.done == [("set", "Username", "xx.smith"), ("set", "Email", "jj@example.org"), ("set", "Phone", "+15550111789")] and "Secret" not in said, (said, w.done))
    w = Page((E, "Email ID"), (E, "Account ID"), (B, "Submit"))
    f, _, L = desk(w)
    said = request("fill this in with Email ID: 12345; Account ID: 12345")
    check("email ID cannot take an ID number either", not w.done and "12345" not in said, (w.done, said))
    with TemporaryDirectory() as root, patch.object(agenda, "locked", side_effect=lambda blob, back=False: blob[::-1]):
        def fresh(url="https://forms.example/order"):
            nonlocal f, w, L
            w = Page((E, "Name"), (E, "ID number"), (E, "City"), url=url)
            f, _, L = desk(w)
            f.host.data, f.host.approve = root, lambda *a, **kw: True
        fresh()
        request("fill this in with Name: Ava; City: York")
        path = Path(root) / formdata.PRIVATE
        check("off by default: a fresh desk has neither values nor a file", not path.exists() and not formdata.read(f.host))
        fresh()
        f.host.approve = lambda *a, **kw: False
        request("turn on form memory")
        check("no means memory stays off", not path.exists())
        fresh()
        request("turn on form memory")
        request("fill this in with Name: Ava; City: York; ID number: YT998")
        check("only the fields it filled and read back, passed through the account lock", b"York" not in path.read_bytes() and "YT998" not in str(formdata.read(f.host)))
        fresh("https://other.example/order")
        request("fill this in like last time")
        check("no values at another site with the same labels", not w.done, w.done)
        fresh()
        told = request("fill this in like last time")
        check("the same page after restart: only what he permitted", w.done == [("set", "Name", "Ava"), ("set", "City", "York")] and "last time" in told, (w.done, told))
        fresh()
        told = request("fill this in with Name: Ava; City: Hull")
        check("the review distinguishes changed and unchanged fields before submission", "Name: Ava (you; same since last time)" in told and "City: Hull (you; changed since last time)" in told and len(w.done) == 2, told)
        formdata.forget(f.host, time.time() - 60)
        fresh()
        request("fill this in like last time")
        check("forget recent entries", not w.done)
        request("forget my saved forms")
        check("turn it off and delete the book", not path.exists())


def faults():
    w = Page((T, "There were 2 errors"), (E, "Name", dict(wrong=True, about="Please enter your name")), (E, "Email", dict(value="ada")), (T, "This is not a valid email address"), (E, "Nickname"), (T, "At least 8 characters"), (E, "City", dict(wrong=True)))
    f, s, L = desk(w); said = ask(f, w, "what's wrong with the form"); check("what the page says about each field, and hints are none of it", said == "There were 2 errors. Name: Please enter your name. Email: This is not a valid email address.", said)
    check("and he is at the first one", ask(f, w, "what's in this field").startswith("Name"))
    w = signup(); f, *_ = desk(w); said = ask(f, w, "what's wrong with the form"); check("no complaint: then what is empty", said.startswith("I see no complaint on this page. Still empty: Full name"), said)


def through():
    w = signup(); f, s, L = desk(w); ask(f, w, "go through this form with me"); v = s.voice.said
    check("it begins with how many, and the first", v[-1] == "8 fields. Say the answer, skip, back or stop. Full name, text box, required, empty." and s.mode == "count" and f.busy() and s.ears.whole, v)
    said = tell(f, "Ada Lovelace."); check("the answer goes in, is said back, and the next one comes", w.row("Full name *")["value"] == "Ada Lovelace" and said == ["Ada Lovelace. E-mail address, text box, required, empty."], said)
    said = tell(f, "ada at home dot example", "555 123 456"); check("an address and a number as they are written", w.row("E-mail address")["value"] == "ada@home.example" and w.row("Mobile number")["value"] == "555123456" and said[1].startswith("5 5 5 1 2 3 4 5 6. Country, drop-down"), said)
    check("a drop-down says its choices", "The choices are: Chile, Peru and New Zealand." in said[1], said); said = tell(f, "Spain", "the third one"); check("one that is not there, then one that is", said[0].startswith("That is not one of them.") and w.row("Country")["value"] == "New Zealand" and said[1].startswith("New Zealand. Size, 3 choices"), said)
    said = tell(f, "medium", "back", "leave it"); check("a choice; back says what is chosen; leave it goes on", w.row("Medium")["selected"] and "now Medium" in said[1] and said[2].startswith("Newsletter"), said)
    said = tell(f, "maybe later", "yes please"); check("a tick box wants yes or no", said[0] == "Yes or no?" and w.row("Newsletter")["selected"] and "yours to fill in" in said[1], said)
    n = len(w.done); said = tell(f, "back", "no"); check("no takes the tick away", not w.row("Newsletter")["selected"] and len(w.done) == n + 1, said)
    said = tell(f, "next", "what is still empty"); check("in the middle: what is empty", said[1].startswith("Still empty: Password, which is required"), said)
    said = tell(f, "type skip"); check("the word itself, after type", w.row("Comments (optional)")["value"] == "skip", w.done[-1]); check("the end: what is empty, and that nothing was sent", "That was the form. Still empty: Password, which is required. It is not sent." in said[0] and s.mode == "" and not f.busy(), said)
    check("Submit was not pressed, nor Enter", {x[0] for x in w.done} <= {"set", "click"} and all(x[1] != "Submit" for x in w.done), w.done); check("the ears are given back", s.ears.whole is False and s.ears.longest == 5)
    w.row("Full name *")["value"] = "Ada"; f, s, L = desk(w); ask(f, w, "walk me through this form"); said = [s.voice.said[-1]] + tell(f, "no", "Grace Hopper", "back", "that's right"); check("one that is filled in: it says what stands there. No asks for another", "It says: Ada." in said[0] and said[1] == "What should it say?" and w.row("Full name *")["value"] == "Grace Hopper" and said[4].startswith("E-mail"), said)
    said = tell(f, "go to the comments field", "Submit the form"); check("submit is no order here: it is what he says in that field", all(x[1] != "Submit" for x in w.done) and w.row("Comments (optional)")["value"] == "Submit the form", w.done[-1])
    f, s, L = desk(w := signup()); ask(f, w, "go through this form with me"); f.walk.listen("Stop.", time.perf_counter()); check("stop ends it at once", s.stops == 1 and not f.busy() and s.mode == "" and "nothing was sent" in f.modes[-1][1], f.modes); tell(f)
    f, s, L = desk(w := signup()); ask(f, w, "go through this form with me"); w.slips = {2}; said = tell(f, "Ada"); check("a box that takes nothing: told, and it stays there", said[0].startswith("That did not go in") and f.walk.now.name == "Full name", said)
    said = tell(f, "hold on", "Ada Lovelace", "I'm back"); check("on hold nothing is filled in", len(w.done) == 1 and said[-1].startswith("Full name"), (w.done, said))
    w.after = lambda r: setattr(w, "body", Page((B, "Home"),).body); w.slips = set(); said = tell(f, "Ada"); said += tell(f, "Ada") if f.busy() else []; check("another page: it stops and says so", not f.busy() and "did not send" in said[-1], said)
    f, s, L = desk(w := signup()); ask(f, w, "go through this form with me"); s.voice.saying = ["x"]; f.walk.loud = .1; s.ears.peak = .02; f.walk.listen("text box required", 0); check("its own voice in the microphone is no answer", f.walk.phrases.empty() and s.voice.said[-1] == "(goes on)", s.voice.said)
    s.ears.peak = .1; f.walk.listen("Ada", 0); f.walk.phrases.put(("Lovelace.", 0)); text, _ = f.walk.phrases.get(); check("a breath in the middle of a name", f.walk.rest(text, f.walk.phrases, .05) == ("Ada Lovelace.", None)); f.walk.phrases.put(("skip", 0)); check("and an order behind it stays one", f.walk.rest("Ada", f.walk.phrases, .05) == ("Ada", ("skip", 0))); f.stop()
    f, s, L = desk(w := signup()); s.state = "idle"; check("without a call it cannot hear him", "press Talk first" in ask(f, w, "go through this form with me"))
    f, s, L = desk(w := signup()); L.risk = lambda step, window: "Type it in PowerShell"; check("not where each line needs a yes", "asking each time" in ask(f, w, "go through this form with me") and not f.busy())


def asks():
    for yes in (True, False):
        w = Page((C, "Accept the terms"), (R, "Keep my account", dict(nth=1)), (R, "Delete my account", dict(nth=2)), (E, "Name")); f, s, L = desk(w, yes)
        said = ask(f, w, "tick the terms box"); check(f"agreeing to something asks: {yes}", len(f.asked_) == 1 and "Accept" in f.asked_[0][0] and w.row("Accept the terms")["selected"] == yes and (yes or said.startswith("No")), (said, f.asked_))
        w = Page((C, "Accept the terms"), (R, "Keep my account", dict(nth=1)), (R, "Delete my account", dict(nth=2)), (E, "Name")); f, s, L = desk(w, yes); ask(f, w, "go through this form with me"); said = tell(f, "yes")
        check(f"on the way too, and his answer goes where it always goes: {yes}", len(f.asked_) == 1 and f.asked_[0][1] == "" and s.mode == "count" and s.ears.whole and w.row("Accept the terms")["selected"] == yes, (said, f.asked_)); check("and it goes on from there", ("choices" in said[-1]) == yes and ("left that one" in said[-1]) != yes, said)
        yes or tell(f, "skip"); said = tell(f, "delete my account"); check(f"a choice that deletes asks: {yes}", len(f.asked_) == 2 and "Delete" in f.asked_[1][0] and w.row("Delete my account")["selected"] == yes, (said, f.asked_)); f.stop()


def way_out():
    """He gets out of it however he says so, and nothing goes where he did not hear that it goes."""
    for t in ("I'm done", "quit", "exit", "that's enough", "stop the form", "stop filling in the form", "cancel the form", "leave the form", "let me out of here", "I want to stop"):
        f, s, L = desk(w := signup()); ask(f, w, "go through this form with me"); tell(f, t); check(f"out: {t}", not f.busy() and not w.done and s.mode == "", w.done)
    f, s, L = desk(w := signup()); ask(f, w, "go through this form with me"); s.stop = lambda: None; f.walk.listen("stop", time.perf_counter()); check("a stop that a job took for itself ends it as well", not f.busy())
    f, s, L = desk(w := signup()); ask(f, w, "go through this form with me"); L.halted = True; tell(f, "Ada"); check("hands that were stopped: it does not go on asking for nothing", not f.busy() and not w.done)
    f, s, L = desk(w := signup()); ask(f, w, "go through this form with me"); wrote = []; s.written, s.settled, s.pending = wrote.append, lambda *a: wrote.append("settled"), dict(x=1); f.walk.listen("yes", time.perf_counter(), typed=True); check("a yes in writing is no spoken one: it goes the way of all that is typed", wrote == ["yes"] and s.mode == "", wrote); s.pending = None; f.stop()
    f, s, L = desk(w := signup()); ask(f, w, "go through this form with me"); gaming.closed = lambda *a, **k: "That one is private"; n = len(w.reads); said = tell(f, "Ada"); gaming.closed = lambda *a, **k: None; check("private by now: not read, nothing in it", not f.busy() and not w.done and len(w.reads) == n and "private" in said[0], said)
    w = Page((E, "First name"), (E, "Email")); f, s, L = desk(w); ask(f, w, "go through this form with me"); w.body[0]["label"] = "Name of your bank"; said = tell(f, "Ada"); check("the same box is another field by now: asked anew", not w.done and said[0].startswith("The form changed. Name of your bank"), (w.done, said)); said = tell(f, "None"); check("and then it takes the answer", w.done == [("set", "Name of your bank", "None")], w.done); f.stop()
    w = Page((E, "First name"), (E, "Email")); f, s, L = desk(w); ask(f, w, "go through this form with me"); w.body[0]["label"] = "Card number"; said = tell(f, "4111 1111"); check("nor is a card number taken there", not w.done and "4111" not in said[0], said); f.stop()
    w = Page((D, "Status", dict(value="Open")), (D, "Colour"), (E, "Name"), options={1: ["Open", "Done"], 2: ["Red", "Green", "Blue"]}); f, s, L = desk(w); ask(f, w, "go through this form with me"); tell(f, "done", "the last one"); check("a choice that is called Done, and the last one of the choices", f.busy() and w.done == [("set", "Status", "Done"), ("set", "Colour", "Blue")], w.done); f.stop()
    w = signup(); w.row("Mobile number")["value"] = "555"; w.row("Full name *")["value"] = "Ada"; f, s, L = desk(w); ask(f, w, "go through this form with me"); said = tell(f, "clear the phone number field", "777 888"); check("clear another field: that one, not this one", w.row("Full name *")["value"] == "Ada" and w.done == [("set", "Mobile number", ""), ("set", "Mobile number", "777888")], (w.done, said)); f.stop()
    w = Page((E, "First name", dict(value="Ada")), (E, "Last name", dict(value="L")), (C, "News")); f, s, L = desk(w); said = ask(f, w, "clear the name field"); check("clear the name field, and there are two: neither", not w.done and "First name and Last name" in said, said)
    ask(f, w, "go to the first name field"); said = ask(f, w, "clear the name field"); check("  and at one of them it is that one, not the next", w.done == [("set", "First name", "")] and w.row("Last name")["value"] == "L", (w.done, said))
    w = Page((E, "Name", dict(value="Ada")), (E, "Name", dict(value="L")), (C, "News")); f, s, L = desk(w); said = ask(f, w, "clear the name field"); check("two of the very same name: neither", not w.done and "2 fields called Name" in said, (w.done, said))
    for on in (False, True):
        w = Page((C, "News", dict(selected=on)), (E, "Name")); f, s, L = desk(w); ask(f, w, "go through this form with me"); tell(f, "clear this field"); check(f"clear a box that is {'on: off' if on else 'off: it stays off'}", w.row("News")["selected"] is False and len(w.done) == on, w.done)
    for stuck in (False, True):
        w = Page((C, "All news", dict(selected=None)), (E, "Name")); f, s, L = desk(w)
        if stuck: w.after = lambda r: r.update(selected=None)
        said = ask(f, w, "go through this form with me"), tell(f, "clear this field"); on = w.row("All news")["selected"]
        check(f"a box that is partly ticked: {'it stays so, and he is told' if stuck else 'cleared, and that is seen'}", (on is None and f.walk.at == 0 and "did not take it" in " ".join(said[1])) if stuck else on is False and f.walk.at == 1, (said, on, f.walk.at, w.done)); f.stop()
    w = Page((C, "All news", dict(selected=None)), (E, "Name")); w.after = lambda r: r.update(selected=len(w.done) > 1); f, s, L = desk(w); ask(f, w, "go through this form with me"); tell(f, "the answer is no"); check("the answer is no, at one that is partly ticked and goes off at once: one press", w.row("All news")["selected"] is False and len(w.done) == 1 and f.walk.at == 1, (w.done, f.walk.at)); f.stop()
    for more in ((), ((C, "All news"),)):
        w = Page((C, "All news", dict(selected=None)), (E, "Name"), *more); w.after = lambda r: r.update(id=r["id"] + 50); f, s, L = desk(w); ask(f, w, "go through this form with me"); said = tell(f, "clear this field")
        check(f"the page draws it anew at every press{': and there are two of that name, so none is guessed' if more else ''}", len(w.done) == 1 if more else w.row("All news")["selected"] is False and len(w.done) == 2 and f.walk.at == 1, (said, w.done, f.walk.at)); f.stop()
    w = Page((C, "Select all", dict(selected=None)), (C, "Apples")); w.after = lambda r: (r.update(id=r["id"] + 50, selected=True), w.body[1].update(label="Pears")); f, s, L = desk(w); ask(f, w, "go through this form with me"); said = tell(f, "clear this field")
    check("another list with a box of the same name came up: that one is left alone", len(w.done) == 1 and w.row("Select all")["selected"] is True, (said, w.done)); f.stop()
    w = Page((E, "Email"), (E, "Name"), (E, "Email")); f, s, L = desk(w); ask(f, w, "go through this form with me"); tell(f, "go to the email field"); check("two of one name on the way: the next one", f.walk.at == 2, f.walk.at); f.stop()
    w = signup(); f, s, L = desk(w); ask(f, w, "go to the country field"); ask(f, w, "what are the choices"); f.noted("what are the choices", {}); check("the third one is of the choices", (f.quick("the third one", w) or {}).get("name") == "New Zealand"); f.noted("find me a restaurant", dict(steps=[dict(do="answer")])); check("something else was told since: the third one is of that", f.quick("the third one", w) is None)
    p = Page((R, "Yes", dict(nth=0)), (R, "No", dict(nth=0)), (R, "Yes", dict(nth=0)), (R, "No", dict(nth=0))); g, *_ = desk(p); ask(g, p, "next field"); said = ask(g, p, "the third one"); check("two choices of one name: none is guessed", not p.done and "2 choices called Yes" in said, (p.done, said))
    for n in ("Passwort", "Mot de passe", "Contrase\u00f1a", "Kartennummer", "Secret answer", "Mother's maiden name", "Enter the code we sent"): check(f"his alone: {n}", formfill.Form(Page((E, n), (E, "Name"))).all[0].his)
    for n in ("Postcode", "Promo code", "Country code", "Name", "Question"): check(f"not his alone: {n}", not formfill.Form(Page((E, n), (E, "Name"))).all[0].his)
    f, s, L = desk(w := signup()); ask(f, w, "go to the email field"); check("what stands in a form stays out of the logs", s.hush)


def in_the_app():
    """Through the program's own door: app.Session gives his words to whoever is on, and gets him out when that one is broken."""
    import io, app
    class Call(app.Session):
        def __init__(self, host): self.host, self.mode, self.alone, self.hush, self.lane, self.turn, self.file, self.sent, self.voice = host, "count", True, False, threading.RLock(), [], io.StringIO(), [], Fake(hush=lambda: None, know=lambda t: None)
        def push(self, **m): self.sent.append(m)
        def no_head(self): pass
    f, s, L = desk(w := signup()); ask(f, w, "go through this form with me"); got = []; f.host.formfill, f.host.broken = f, lambda *a: None; f.host.count = Fake(held=False, on=False, listen=lambda text, began, **k: got.append((text, k)), hush=lambda: got.append("hush"), stop=lambda: got.append("stop"))
    c = Call(f.host); c.counts("Ada", 5.0); c.counts("Grace", 6.0, typed=True); check("his words go to the walk", [f.walk.phrases.get(timeout=2) for _ in range(2)] == [("Ada", 5.0), ("Grace", 6.0)] and not got, got)
    c.log("here", text="Ada Lovelace"); c.log("said", text="Ada Lovelace. E-mail"); check("nothing of it stands in the log, nor does what is said back", "Ada" not in c.file.getvalue() and "(not kept)" in c.file.getvalue(), c.file.getvalue())
    c.log("step", text="Set Address to 12 Elm Street", ok=True, ms=5); check("nor the step that fills it in", "Elm" not in c.file.getvalue() and '"ok": true' in c.file.getvalue(), c.file.getvalue())
    c.before_it, c.dictation = "count", Fake(on=False); c.quiet_till = None; c.dictated("x"); check("he dictated in the middle: back to the form", c.mode == "count", c.mode)
    f.walk.listen = lambda *a, **k: 1 / 0; c.mode = "count"; c.counts("Ada", 7.0); check("a broken walk lets him go, and gives the ears back", not f.busy() and c.mode == "" and s.ears.whole is False and s.ears.longest == 5, (f.busy(), c.mode))
    c.mode = "count"; c.dictated("x"); check("it ended while he dictated: not back into it", c.mode == "", c.mode)
    c.mode = "count"; c.counts("mugs six", 8.0); check("without a walk they go to the count", got == [("mugs six", {})] and c.mode == "count", got); c.log("here", text="mugs six"); check("which may stand in the log", "mugs six" in c.file.getvalue())
    f.host.count.on = True; c.dictated("x"); check("back to the count too", c.mode == "count"); f.host.count.listen = lambda *a, **k: 1 / 0; c.counts("mugs", 9.0); check("a broken count lets him go as well", got[-1] == "stop" and c.mode == "", got)


def until(test, wait=6):
    end = time.time() + wait
    while not (r := test()) and time.time() < end: time.sleep(.01)
    return r


def by_itself():
    """The way it runs in the program: phrases come in, a thread takes them, and somebody else's question comes in between."""
    f, s, L = desk(w := signup()); ask(f, w, "go through this form with me"); threading.Thread(target=f.walk.work, args=(f.walk.phrases,), daemon=True).start()
    f.walk.listen("Ada", time.perf_counter()); f.walk.listen("Lovelace.", time.perf_counter()); check("two phrases, one name", until(lambda: w.row("Full name *")["value"] == "Ada Lovelace") and until(lambda: s.voice.said[-1].startswith("Ada Lovelace. E-mail")), (w.done, s.voice.said))
    s.pending = dict(x=1); check("a question of somebody else: his words go to it", until(lambda: s.mode == "") and f.walk.on, s.mode); n = len(s.voice.said); s.pending = None; check("and then the field is asked again", until(lambda: s.mode == "count" and len(s.voice.said) > n) and s.voice.said[-1].startswith("E-mail"), s.voice.said[-2:])
    said = []; s.pending, s.settled = dict(x=1), lambda text, began: said.append(text); f.walk.listen("yes", time.perf_counter()); check("nor is a yes to it ever written into the form", said == ["yes"] and not w.row("E-mail address")["value"], said); s.pending = None; f.stop(); check("over", s.mode == "" and not f.walk.on)


if __name__ == "__main__":
    meanings(); names(); misheard(); correction_context(); one_by_one(); classic(); tick_recheck(); his_alone(); repeat_form(); faults(); through(); asks(); way_out(); by_itself(); in_the_app()
    print("all good" if not bad else f"{len(bad)} wrong: {bad}"); sys.stdout.flush(); __import__("os")._exit(bool(bad))
