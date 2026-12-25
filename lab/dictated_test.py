"""What he dictated, once more: "bring back what I just dictated". No window, no model, no sound: the box is a pretended one, and so is Windows' answer to what the cursor is in.

    python lab/dictated_test.py
"""
from here import LAB, ROOT
import os, sys, time
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import dictate, dictate_test, dictated, host, native, page, pc, plain, privacy, reflex, sent, undo
bad, n = [], 0


def check(name, got, want=True):
    global n
    n += 1; ok = got == want
    if not ok: bad.append(name); print("FAIL ", name, "\n        got ", repr(got), "\n        want", repr(want), flush=True)


LOOK = [False]                      # what a look at the place says: nothing special, private, or nobody knows
REAL_SHY, dictate.shy = dictate.shy, lambda hwnd: LOOK[0]
SHUT = set(); sent.BOOK.shut = lambda h: h in SHUT


def call(old=None, **settings):
    """A pretend call with a box, and the add-on. old: the add-on that is there already."""
    s, d, p = dictate_test.pad(**settings); d.drop(); s.over.clear(); s.pushed.clear(); p.app = "notepad.exe"
    s.desktop.front = 1; s.terppilot.past, s.terppilot.steps, s.terppilot.host, s.terppilot.guest = undo.Past(), [], None, None; s.host.addons = {}; h = Fake(s=s, hands=None, terppilot=s.terppilot, asked=[], addons=s.host.addons); h.approve = lambda what, item="": h.asked.append(what)
    a = old or dictated.Dictated(h); a.host = h; s.host.addons["dictated"] = a; return s, p, a


def dictation(s, *said, end="finish", key=False):
    """One go of it. end: finish, or drop, which is what stop and Escape do."""
    time.sleep(.02)          # the clock of Windows moves every 16 ms, and what began in the very tick of a "forget" is not kept, on purpose
    d = s.dictation = dictate.Dictation(s); d.start(key, {}); until(lambda: d.sure or d.secret or LOOK[0] is None)
    for t in said: d.show(t) if key else d.add(t)
    if key and end == "finish": d.text = d.raw = said[-1]
    getattr(d, end)() if end else None; return d


def until(ok, wait=2):
    end = time.time() + wait
    while not (got := ok()) and time.time() < end: time.sleep(.01)
    return got


def say(a, text, window):
    goal = reflex.gist(text); step = a.quick(reflex.plain(reflex.smooth(goal)), window)
    if not step: a.noted(goal, {}); return None
    try: back = a.serve(step, window) or a.told(step)
    except pc.Trouble as e: back = f"! {plain.why(e)}"
    a.noted(goal, {}); return back


words = lambda a: [x.text for x in a.list]
BACK = "Bring back what I just dictated."


def brought():
    s, p, a = call(); check("nothing there: he hears why", say(a, BACK, p).startswith("! I have nothing you dictated"), True)
    dictation(s, "The lamp is on the table."); check("a finished one is kept", words(a), ["The lamp is on the table."])
    p.text = ""; dictate.Box.before = lambda b, k: b.window.text[-k:]
    check("and comes back where the cursor is", (say(a, BACK, p), p.text), ("Typed what you dictated", "The lamp is on the table."))
    back = undo.asked("undo that") and s.terppilot.past.done[-1]; back.back(); check("undo that takes it away", p.text, "")
    dictation(s, "Hello Sam.", "This was stopped.", end="drop"); check("a stopped one is kept as well, the newest first", words(a), ["Hello Sam. This was stopped.", "The lamp is on the table."])
    dictation(s, "Half a sentence that he was", end="drop", key=True); check("stopped while he held the key, and nothing was typed", words(a)[0], "Half a sentence that he was")
    p.text = ""; r = say(a, "Type that again here.", p); check("of several he hears which one it is", (p.text, "the last of 3: 6 words, just now" in r, "one before that" in r), ("Half a sentence that he was", True, True))
    check("and never its words", "sentence" in r, False)
    r = say(a, "No, the one before that.", p); check("the one before that takes the place of the other", (p.text, "number 2 of 3" in r), ("Hello Sam. This was stopped.", True))
    p.text += " (mine)"; r = say(a, "the one before that", p); check("what he wrote behind it stays, and he hears that", ("(mine)" in p.text, "still there" in r, p.text.endswith("the lamp is on the table.") or p.text.endswith("The lamp is on the table.")), (True, True, True))
    check("no further back than there is", say(a, "the one before that", p), "! that was the oldest one I have"); p.text = ""
    r = say(a, "what did I dictate?", p); check("a list, without the words and typing nothing", (r.startswith("3 texts"), "lamp" in r, p.text), (True, False, "")); check("by number", (say(a, "Type dictation three here", p)[:10], p.text), ("Here it is", "The lamp is on the table."))
    check("a number there is not", say(a, "type dictation 5", p), "! there are only 3")
    for i in range(6): dictation(s, f"Number {i} is here.")
    check("five at most", (len(a.list), words(a)[0]), (5, "Number 5 is here.")); a.list[-1].at -= dictated.AGE + 1; check("and an hour at most", len(a.texts()), 4)
    dictation(s, "Hello Sam.", "The lamp is here.", "Scratch that."); check("what he took back himself does not come back", words(a)[0], "Hello Sam.")


def places():
    s, p, a = call(); d = dictation(s, "This went to the first box.", end=None); p.row = dict(id=2, role="Edit"); d.box.here = lambda s: False; p.text = ""; d.add("And this to the second."); d.finish()
    check("he went on in another box: all of it, once", (words(a), p.text.strip()), (["This went to the first box. And this to the second."], "And this to the second."))
    s, p, a = call(); d = dictation(s, "Meant for the letter.", end=None); s.desktop.front = 2; d.where = 1; d.add("Another window came up."); d.finish(); check("another window came up: the rest is here too", words(a), ["Meant for the letter. Another window came up."])
    s, p, a = call(); p.row = None; dictation(s, "There was no box."); check("no box at all", words(a), ["There was no box."]); check("and there still is none: it says so and keeps the text", (say(a, BACK, p), len(a.list)), ("! Click into the box first. I still have the text", 1))
    # what must not be typed
    s2, p2, _ = call(a); p2.row = dict(id=1, role="Edit", is_password=True); check("never typed into a password box", (say(a, BACK, p2), p2.text), ("! Not into a password box. I still have the text", ""))
    s2, p2, _ = call(a); s2.terppilot.risk = lambda step, w: "terminal"; check("nor into a terminal", (say(a, BACK, p2), p2.text), ("! Not into a terminal. I still have the text", ""))
    try: a.serve(dict(do="dictated", act="put", n=1), p2); check("a step that a model wrote", False)
    except pc.Trouble: check("a step that a model wrote types nothing", p2.text, "")
    s2, p2, _ = call(a); s2.terppilot.guest = object(); r = say(a, BACK, p2); check("nor does another program get it", (r[:1], p2.text), ("!", "")); check("the planner is told nothing", (dictated.Dictated.PROMPT, hasattr(a, "around")), ("", False))
    s2, p2, _ = call(a); dictate.Box.before = lambda b, k: None; check("a box that cannot be read: no claim", "cannot read that box" in say(a, BACK, p2)); dictate.Box.before = lambda b, k: b.window.text[-k:]


def never():
    s, p, a = call(); p.row = dict(id=1, role="Edit", is_password=True); dictation(s, "open sesame"); check("into a password box: not kept", words(a), [])
    s, p, a = call(); LOOK[0] = True; dictation(s, "open sesame", end="drop", key=True); check("held at a password box or private window, and stopped before anything was typed: not kept", words(a), [])
    LOOK[0] = None; native.u.IsWindow = lambda h: 1; dictation(s, "open sesame"); check("nobody could look: not kept", words(a), []); LOOK[0] = False
    d = dictation(s, "The first is harmless.", end=None); LOOK[0] = True; until(lambda: d.secret); LOOK[0] = False; d.add("open sesame"); d.finish(); check("he was at one in the middle of it: none of it is kept", words(a), [])
    SHUT.add(1); dictation(s, "A private window."); check("a private window: not kept", words(a), []); SHUT.clear()
    d = dictation(s, "Meant for a window.", end=None); LOOK[0] = None; native.u.IsWindow = lambda h: 0; time.sleep(.3); d.drop(); check("the window was closed meanwhile, and had been looked at: kept", words(a), ["Meant for a window."]); LOOK[0] = False
    dictation(s, "My password is hunter2go and more"); check("something that looks like a password", len(a.list), 1)
    d = dictate.Dictation(s); d.start(True, {}); until(lambda: d.sure); d.mark, d.order = Fake(text="x"), lambda text: True; d.show("shorter"); d.drop(); check("an order about marked text is no dictation", len(a.list), 1)
    del s.host.addons["dictated"]; dictation(s, "Switched off."); check("switched off, nothing is kept", (len(a.list), s.dictation.keeper), (1, None))
    # the look itself
    was, look, secret = page.client, REAL_SHY, [False]; page.client = lambda: Fake(GetFocusedElement=lambda: Fake(CurrentIsPassword=secret[0])); names, privacy.names.shut = privacy.names.shut, lambda h, url=None: h == 7 and "Bank"
    SHUT.add(8); check("the look: a usual window, one left alone, a private one, none", [look(h) for h in (1, 7, 8, None)], [False, True, True, True]); secret[0] = True; check("the look: a password box", look(1)); page.client = lambda: 1 / 0; check("the look: nobody can tell", look(1), None)
    SHUT.clear(); page.client, privacy.names.shut = was, names


def forgotten():
    s, p, a = call(); dictation(s, "The old one."); a.list[0].at -= 1800; dictation(s, "The new one."); say(a, BACK, p); a.forget(time.time() - 600)
    check("forget the last ten minutes: only the old one stays, and undo knows nothing", (words(a), [x.do for x in s.terppilot.past.done]), (["The old one."], []))
    d = dictation(s, "Said before he had it forgotten.", end=None); time.sleep(.02); check("his words for it", say(a, "Forget what I dictated", p)[:4], "Done"); check("all gone", words(a), []); d.finish(); check("and what was still being written then does not come after", words(a), [])
    dictation(s, "Once more."); a.close(); check("closed or switched off: gone", words(a), [])
    dictation(s, "For the bank."); a.list[0].place = ("chrome.exe", "Accounts - Chase", "https://chase.com/"); hides, privacy.names.hides = privacy.names.hides, lambda app="", title="", url="": "chase" in url; check("an app he had left alone since then", a.texts(), []); privacy.names.hides = hides
    import memory
    dictation(s, "Once more."); m = Fake(host=Fake(addons=s.host.addons, said="forget everything"), ways={}, meant=[], notes=Fake(all=lambda x=0: [], lines=lambda x=0: []), back=lambda step: False); memory.Memory.drop(m, dict(do="forget", all=True)); check("forget everything", words(a), [])
    check("no log line and no message for the bar that is not the one while he speaks", [m for m in s.pushed if m["t"] not in ("mode", "clip") and "Once more" in str(m)], [])


def mended():
    """What a reviewer found."""
    def two(*more):
        s, p, a = call(); [dictation(s, t) for t in ("One is old.", "Two is new.", *more)]; p.text = ""; return s, p, a
    s, p, a = two(); say(a, BACK, p); s2, p2, _ = call(a); p2.at, s2.desktop.front = dict(window_id=2), 2; r = say(a, "the one before that", p2)
    check("he is in another window by now: nothing is taken out of the first", (p.text, p2.text, "still there" in r), ("Two is new.", "One is old.", True))
    s, p, a = two(); say(a, BACK, p); s.desktop.front = 2
    try: s.terppilot.past.done[-1].back(); check("undo that from another window", False)
    except undo.Left: check("undo that from another window leaves it", p.text, "Two is new.")
    s, p, a = two(); say(a, BACK, p); s.terppilot.risk = lambda step, w: "terminal"; check("the next one cannot be typed: the other one stays", (say(a, "the one before that", p)[:20], p.text), ("! Not into a termina", "Two is new."))
    s, p, a = two(); say(a, BACK, p); was, dictated.styles.outward = dictated.styles.outward, lambda *x: "a formula"; check("and so it does after a no", (say(a, "the one before that", p), p.text), ("! it was not typed", "Two is new.")); dictated.styles.outward = was
    s, p, a = two(); say(a, BACK, p)
    def slow(text): raise dictate.NoBox(dictate.SLOW)
    a.box.show = slow; check("a page that does not keep up: he hears that", "did not keep up" in say(a, "the one before that", p))
    s, p, a = two("Three is newest."); say(a, "type dictation 3", p); a.list[-1].at -= dictated.AGE + 1; check("its hour is over meanwhile: the one before it is not the newest", (say(a, "the one before that", p), p.text), ("! that was the oldest one I have", "One is old."))
    s, p, a = two(); say(a, "type dictation 2", p); p.text = ""; say(a, "type that again", p); check("type that again: the one he has just had back", p.text, "One is old.")
    me = Fake(past=undo.Past(), host=None); undo.after(me, dict(do="dictated", act="list"), p, (0, None)); check("a list is nothing to undo", me.past.done, [])


def spoken():
    s, p, a = call(); dictation(s, "The lamp."); dictation(s, "The table."); q = lambda t: (lambda step: step and (step["act"], step.get("n")))(a.quick(reflex.plain(reflex.smooth(reflex.gist(t))), p))
    for t in (BACK, "Can you bring back my last dictation?", "type what I dictated again", "paste the last thing I dictated here please", "bring my dictation back", "put what I just dictated in here", "write that again here", "Type that again", "get back everything I dictated"): check("his words: " + t, q(t), ("put", 1))
    for t in ("forget what I just dictated", "forget my dictations", "forget everything I dictated"): check("his words: " + t, q(t), ("forget", None))
    for t in ("type what I say", "type everything I say", "bring back the window", "bring that back", "bring it back", "undo that", "paste that again", "paste it here", "do that again", "say that again", "play that again", "type hello again", "type that again in the search box", "write what I dictated to Tom in a mail", "delete what I just dictated", "forget that", "forget everything", "the one before that",
              "the previous one", "what did I say", "open my notes", "type dictation", "read what I dictated", "dictate a letter", "stop dictating", "put what I dictated into my shopping list"): check("not for here: " + t, q(t), None)
    a.noted("type hello", {}); check("something else was done since: \"type that again\" is about that", (q("type that again here"), q(BACK)), (None, ("put", 1)))
    say(a, BACK, p); check("right behind it, the one before that", q("the one before that"), ("older", None)); a.noted("read the second mail", {}); check("and not after another request", q("the one before that"), None)
    first = list(host.ADDONS); check("it is asked before the saved texts, and the quiz before it", first.index("quiz") < first.index("dictated") < first.index("styles"))


if __name__ == "__main__":
    for part in (brought, places, never, forgotten, mended, spoken): part()
    print(f"{n - len(bad)} of {n}" + ("" if not bad else "   FAILED")); sys.stdout.flush(); os._exit(bool(bad))
