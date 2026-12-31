"""undo.py's CONTRACT: what each kind of step leaves behind, and that "undo that" never passes over what is out already for something older.

    python lab/undone_test.py                 no model, no window: a form in memory, and a file in a folder of its own
"""
from here import LAB, ROOT, SCRATCH
import ast, os, shutil, sys, threading, types
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import bulk, hands, pilot, plain, rest, undo
SRC, D, bad = Path(ROOT), Path(SCRATCH) / "undone", []
SRC = SRC if (SRC / "undo.py").exists() else SRC / "src"
Fake = types.SimpleNamespace


def check(name, ok, got=""):
    ok or bad.append(name); print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(got)[:400]}", flush=True)


def kinds():
    """Every kind that a part in src says it does, read from the files, so that no part has to start for it."""
    for p in sorted(SRC.glob("*.py")):
        for c in ast.walk(ast.parse(p.read_text("utf-8-sig"))):
            for a in c.body if isinstance(c, ast.ClassDef) else ():
                for t in a.targets if isinstance(a, ast.Assign) else ():
                    pairs = zip(t.elts, a.value.elts) if isinstance(t, ast.Tuple) and isinstance(a.value, ast.Tuple) else [(t, a.value)]
                    for n, v in pairs:
                        if getattr(n, "id", "") == "DO":
                            yield from ((x, p.name) for x in (ast.literal_eval(v) if isinstance(v, (ast.Set, ast.Tuple, ast.List, ast.Dict)) else ()))


class Form:
    """Boxes and a button in a program. stop: at how many rows he says stop."""
    app = title = "Members"; blind, painted, text = False, None, ""
    def __init__(s): s.now, s.saved, s.stop, s.at, s.snapshot = dict(Name="", Email=""), [], None, dict(window_id=0), 0; s.read()
    def read(s): s.labels, s.rows = [], {i: dict(role="Edit", label=k, value=v) for i, (k, v) in enumerate(s.now.items(), 1)} | {9: dict(role="Button", label="Register", value=None)}; return s
    def call(s, what, element_token, value=None, **at):
        if what == "set_value": s.now[s.rows[int(element_token.split(":")[1])]["label"]] = value
        else: s.saved.append(tuple(s.now.values())); s.now = dict(Name="", Email=""); s.L.halted = len(s.saved) == s.stop
        return dict(ok=True, text="")


class Reads:
    """A part that only looks something up."""
    DO, text = {"weather", "peek", "recall", "newkind"}, "It is dry."
    def serve(s, step, window): return s.text


def room():
    form, yes = Form(), []
    form.L = L = pilot.TerpPilot(Fake(call=form.call), Fake(knows=""), lambda *a, **k: yes.append(a) or True, lambda *a, **k: None)
    vars(L).update(guest=None, spoken="put these into the form", order="", goal="", began=1, first=0, waited=0, halted=False)
    sheet = [["Name", "Email"]] + [[f"Person {n}", f"p{n}@x.example"] for n in range(12)]
    host = Fake(terppilot=L, hands=L.hands, push=lambda **m: None, approve=L.approve, private=lambda: None, shown=0, said="", order="", system=None, log=lambda *a, **k: None, title=lambda n: n,
                gdocs=Fake(beyond="", rows=lambda name: (list(enumerate(sheet)), "Members")))
    host.addons = dict(bulk=bulk.Bulk(host), rest=rest.Rest(host), reads=Reads()); host.owner = lambda do: next((a for a in host.addons.values() if do in a.DO), None); L.host = host
    return form, L, host


def moved(L):
    """An older request of his: a file was moved."""
    shutil.rmtree(D, True); (D / "to").mkdir(parents=True); a, b = D / "a.txt", D / "to" / "a.txt"; a.write_text("x"); L.past.begin(); os.replace(a, b)
    L.past.add("files", "a.txt", lambda: os.replace(b, a)); L.past.begin(); return a


def back(L):
    L.past.begin(); return undo.take(L, dict(do="undo"))


EACH = dict(do="each", rows="sheet Members", then=[9])


def table():
    found, code = dict(kinds()), undo.CONTRACT
    check(f"the {len(found)} kinds are read from the files", {"rest", "each", "sys", "recall", "his turn"} <= found.keys() and len(found) > 45, found)
    lost = {k: f for k, f in ({**found, **dict.fromkeys(pilot.HOST, "pilot.py")}).items() if k not in code}; check("each of them stands in undo.CONTRACT", not lost, lost)
    old = code.keys() - found.keys() - pilot.HOST; check("and nothing there is gone from the program", not old, old)
    check("with one of the four words", set(code.values()) == {"reads", "notes", "final", "unknown"}, code)
    odd = [k for k, v in undo.QUIET.items() if k not in code or v is None and code[k] == "final" and k != "rest" or v is not None and code[k] != "final"]; check("QUIET and CONTRACT say the same", not odd, odd)


def forms():
    form, L, host = room(); a = moved(L)
    L.serve(dict(EACH), form); r = back(L); check("each: a list was sent off, and undo says so and leaves the older file where it is", len(form.saved) == 12 and r and not r[0] and '"Register" 12 times' in r[1] and "cannot be taken back" in r[1] and not a.exists(), r)
    r = back(L); check("said once more, it still does not reach for the older one", not a.exists(), r)
    r = undo.take(L, dict(do="undo", what="files")); check("but undo the files does", r[0] and a.exists(), r)
    form, L, host = room(); a = moved(L); form.stop = 3
    try: L.serve(dict(EACH), form); r = "it went on"
    except pilot.Halt: r = "stopped"
    L.halted = False; check("each: he says stop after three rows, and that something is there is known", (r, len(form.saved), L.midway()) == ("stopped", 3, (True, False)), (r, form.saved, L.midway()))
    r = back(L); check("  undo tells of the three", r and '"Register" 3 times' in r[1] and not a.exists(), r)
    form, L, host = room(); a = moved(L); host.gdocs.rows = lambda name: ([(0, ["Name", "Email"])], "Members")
    try: L.serve(dict(EACH), form)
    except pilot.Stop: pass
    r = back(L); check("each: it broke off before the first press, so undo is about the file", r and r[0] and a.exists(), r)
    form, L, host = room(); a = moved(L); L.approve = host.approve = lambda *b, **k: False
    try: L.serve(dict(EACH), form)
    except pilot.No: pass
    r = back(L); check("each: he said no to the card, the same", not form.saved and r and r[0] and a.exists(), r)


def likes():
    """Stopped right after a press that nobody saw through: two can be put back, the third stays, and nothing older is reached for."""
    form, L, host = room(); a = moved(L)
    def press(self, step):
        for i in range(3): self.pressed.append(((f"post {i}",), "Like")); i < 2 and (self.did.append(dict(n=i)), self.done.append(f"post {i}"))
        raise pilot.Halt()
    was, put = (bulk.Bulk.press, bulk.Bulk.back), []; bulk.Bulk.press, bulk.Bulk.back = press, lambda self, items, window: put.extend(items) or []
    try: L.serve(dict(do="each", press="Like"), form)
    except pilot.Halt: pass
    finally: bulk.Bulk.press = was[0]
    L.halted = False; r = back(L); check("likes: he stopped after the third. Two go back, and he hears of the one that stays", len(put) == 2 and r and "2 back" in r[1] and "1 more" in r[1], r)
    r = back(L); bulk.Bulk.back = was[1]; check("  once more: nothing older is reached for", not a.exists() and r and "1 more" in r[1], r)


def rows():
    """rest.py around a stand-in for the filling in: what it learned from his hands has a test of its own."""
    def run(n, stop=False, ready=None):
        form, L, host = room(); a, part = moved(L), host.addons["rest"]; plan = Fake(items=[], spot=None, site="", above=[]); part.ready = ready or (lambda *b: (plan, None)); part.form = lambda *b: form
        def fill(self, step):
            for i in range(n): self.pressed.append(((f"row {i}",), rest.called(dict(do="click", name="Save"))))
            if stop: raise pilot.Halt()
        was, rest.Filler.fill = rest.Filler.fill, fill
        try: L.serve(dict(do="rest", act="go"), form)
        except pilot.Halt: pass
        finally: rest.Filler.fill = was
        return back(L), a, L, form, part
    r, a, *_ = run(40); check("rest: 40 forms were sent off, and undo says so and leaves the older file where it is", r and '"Save" 40 times' in r[1] and not a.exists(), r)
    r, a, *_ = run(7, True); check("rest: stopped after seven, the same", r and '"Save" 7 times' in r[1] and not a.exists(), r)
    r, a, L, form, part = run(5); L.past.done.clear(); a = moved(L); part.ready = lambda *b: (None, "All rows of that list are done."); L.serve(dict(do="rest", act="go"), form)
    r = back(L); check("rest: a later step that sends nothing does not count the rows of the one before", r and r[0] and a.exists(), r)


def looks():
    for do in ("weather", "peek", "recall"):
        form, L, host = room(); a = moved(L); L.serve(dict(do=do), None); r = back(L); check(f"{do}: only a look, so undo moves the file back", r and r[0] and a.exists(), r)
    for step in (dict(do="call", act="muted"), dict(do="saved", act="list"), dict(do="renew", act="look"), dict(do="quiz")):
        form, L, host = room(); a = moved(L); Reads.DO = Reads.DO | {step["do"]}; L.serve(step, None); r = back(L); check(f"{step}: the same", r and r[0] and a.exists(), r)
    form, L, host = room(); a = moved(L); L.serve(dict(do="newkind"), None); r = back(L); check("a kind from somebody else's add-on is said to be done, as before", r and not r[0] and "It is dry" not in r[1] and not a.exists(), r)


def unknown_submit():
    """A lost driver reply on an approved or committing click keeps Undo on this request."""
    class Pipe(hands.Hands):
        def __init__(s, trade, restart=None, life=1):
            s.session, s.driver, s.lock, s.n = "test", "", threading.Lock(), 0
            s.begun, s.closed, s.started, s.cursor = None, False, 0.0, None
            s.p, s.spare, s.lack, s.version = Fake(poll=lambda: None, kill=lambda: None), False, "", "0"
            s.sending, s.asker = threading.Lock(), None
            s.life, s.readers, s.gone = life, set(), set()
            s._trade, s._restart, s.clicks = trade, restart, []
        def again(s):
            if s._restart:
                return s._restart(s)
            s.life += 1
        def trade(s, method, params):
            if params.get("name") == "click":
                s.clicks.append(params["arguments"])
            return s._trade(method, params)

    class Panel:
        app, title, blind, painted, text, old = "FormApp", "Members", False, None, "", False
        def __init__(s, label="Submit", role="Button", snapshot="s1@1"):
            s.at, s.snapshot, s.rows = dict(window_id=0, pid=0), snapshot, {9: dict(role=role, label=label, value=None, enabled=True)}
        def read(s): return s
        def describe(s): return f"{s.title}:{s.rows[9]['role']}:{s.rows[9]['label']}"

    def setup(trade, *, restart=None, approve=True, label="Submit", role="Button", life=1, snapshot="s1@1"):
        pipe, asked, sound = Pipe(trade, restart=restart, life=life), [], []
        L = pilot.TerpPilot(pipe, Fake(knows=""), lambda *a, **k: asked.append(a) or approve, lambda *a, **k: None)
        vars(L).update(guest=None, spoken="submit the form", order="", goal="", began=1, first=0, waited=0, halted=False)
        L.past.begin(); L.past.add("sound", "previous sound", lambda: sound.append(1)); L.past.begin()
        return L, pipe, Panel(label, role, snapshot), asked, sound

    want = plain.sentence(plain.UNCERTAIN)
    for tag, restart in (("restart ok", None), ("restart fails", lambda s: (_ for _ in ()).throw(hands.Handless("driver missing")))):
        L, pipe, win, asked, sound = setup(lambda m, p: (_ for _ in ()).throw(EOFError("driver exited")), restart=restart)
        try: L.act(dict(do="click", id=9), win); err = None
        except Exception as e: err = e
        undo.finished(L)
        cur = [d for d in L.past.done if d.job == L.past.job]
        r1, h1 = back(L), L.past.hint; r2 = back(L)
        check(f"eof submit ({tag}): one click, no success, barrier kept across two generic Undos",
              len(asked) == 1 and len(pipe.clicks) == 1 and isinstance(err, pilot.Stop) and hands.UNKNOWN in str(err) and not L.steps
              and len(cur) == 1 and (cur[0].kind, cur[0].said, cur[0].back, cur[0].settle, cur[0].hint) == ("click", want, None, None, "")
              and r1 == (False, want) and h1 == "" and r2 == (False, want) and not sound,
              (asked, pipe.clicks, err, cur, r1, h1, r2, sound))
        rt = undo.take(L, dict(do="undo", what="sound"))
        check(f"eof submit ({tag}): explicitly targeted older Undo still works", rt == (True, "Put back previous sound.") and sound == [1], (rt, sound))

    # Non-approved committing click (ledger.commits True, held=False): settle and hint must be cleared.
    def eof_and_flip(m, p):
        win.rows[9]["label"] = "Registered"
        raise EOFError("driver exited")
    L, pipe, win, asked, sound = setup(eof_and_flip, label="Register")
    try: L.act(dict(do="click", id=9), win); err = None
    except Exception as e: err = e
    undo.finished(L)
    cur = [d for d in L.past.done if d.job == L.past.job]
    r1, h1 = back(L), L.past.hint; r2 = back(L)
    check("eof committing click without approval: settle and hint cleared, barrier holds",
          not asked and len(pipe.clicks) == 1 and isinstance(err, pilot.Stop) and not L.steps
          and len(cur) == 1 and (cur[0].kind, cur[0].said, cur[0].back, cur[0].settle, cur[0].hint) == ("click", want, None, None, "")
          and r1 == (False, want) and h1 == "" and r2 == (False, want) and not sound,
          (asked, pipe.clicks, err, cur, r1, h1, r2, sound))

    # PICKS role on a commit click becomes a non-reversible click so restore() cannot drop it.
    L, pipe, win, asked, sound = setup(lambda m, p: (_ for _ in ()).throw(EOFError("driver exited")), label="Submit", role="ListItem")
    inner = []; L.past.add("text", "draft note", lambda: inner.append(1))
    try: L.act(dict(do="click", id=9), win); err = None
    except Exception as e: err = e
    undo.finished(L)
    cur = [d for d in L.past.done if d.job == L.past.job]
    r1 = back(L); r2 = back(L)
    check("eof commit on PICKS role stays a click barrier and protects earlier steps",
          len(pipe.clicks) == 1 and isinstance(err, pilot.Stop) and cur[-1].kind == "click"
          and r1 == (False, want) and r2 == (False, want) and not inner and not sound,
          (asked, pipe.clicks, err, cur, r1, r2, inner, sound))

    # Denial control: zero clicks, no barrier.
    L, pipe, win, asked, sound = setup(lambda m, p: dict(content=[dict(type="text", text="ok")], life=1), approve=False)
    try: L.act(dict(do="click", id=9), win); err = None
    except Exception as e: err = e
    undo.finished(L); r = back(L)
    check("denial control: zero clicks and no barrier",
          len(asked) == 1 and not pipe.clicks and isinstance(err, PermissionError) and not L.steps
          and r == (True, "Put back previous sound.") and sound == [1], (asked, pipe.clicks, err, r, sound))

    # Stale token control: zero clicks, no barrier.
    L, pipe, win, asked, sound = setup(lambda m, p: dict(content=[dict(type="text", text="ok")], life=2), life=2, snapshot="s1@1")
    try: L.act(dict(do="click", id=9), win); err = None
    except Exception as e: err = e
    undo.finished(L); r = back(L)
    check("stale token control: zero clicks and no barrier",
          len(asked) == 1 and not pipe.clicks and isinstance(err, pilot.Stop) and hands.STALE in str(err) and not L.steps
          and r == (True, "Put back previous sound.") and sound == [1], (asked, pipe.clicks, err, r, sound))

    # Unmarked error text control: driver reply containing hands.UNKNOWN text (and spoofed key) never triggers barrier.
    L, pipe, win, asked, sound = setup(lambda m, p: dict(isError=True, unknown=True, content=[dict(type="text", text=hands.UNKNOWN)], life=1))
    try: L.act(dict(do="click", id=9), win); err = None
    except Exception as e: err = e
    undo.finished(L); r = back(L)
    check("unmarked error text control: never inferred from error text, no barrier",
          len(asked) == 1 and len(pipe.clicks) == 1 and isinstance(err, pilot.Stop) and not L.steps
          and r == (True, "Put back previous sound.") and sound == [1], (asked, pipe.clicks, err, r, sound))

    # Non-approved, non-committing click on EOF leaves no barrier.
    L, pipe, win, asked, sound = setup(lambda m, p: (_ for _ in ()).throw(EOFError("driver exited")), label="Details")
    try: L.act(dict(do="click", id=9), win); err = None
    except Exception as e: err = e
    undo.finished(L); r = back(L)
    check("non-committing click on EOF leaves no barrier",
          not asked and len(pipe.clicks) == 1 and isinstance(err, pilot.Stop)
          and r == (True, "Put back previous sound.") and sound == [1], (asked, pipe.clicks, err, r, sound))

    # Ordinary successful undo still works (checkbox click reversed, then older inverse reachable).
    def toggle(m, p):
        win.rows[9] = dict(win.rows[9], selected=not win.rows[9]["selected"])
        return dict(content=[dict(type="text", text="ok")], life=1)
    L, pipe, win, asked, sound = setup(toggle, label="Dark mode", role="CheckBox")
    win.rows[9]["selected"] = False
    was_there, undo.there = undo.there, lambda h: True
    try:
        L.act(dict(do="click", id=9), win)
        undo.finished(L)
        L.past.begin(); r1 = L.take_back(dict(do="undo"))
        r2 = back(L)
    finally:
        undo.there = was_there
    check("ordinary successful click undo still reverses the click and then reaches older inverse",
          len(pipe.clicks) == 2 and win.rows[9]["selected"] is False and r1 == "Put back Dark mode."
          and r2 == (True, "Put back previous sound.") and sound == [1],
          (pipe.clicks, win.rows[9], r1, r2, sound))


for f in (table, forms, likes, rows, looks, unknown_submit):
    try: f()
    except Exception as e: import traceback; traceback.print_exc(); check(f"{f.__name__} ran to its end", False, repr(e))
shutil.rmtree(D, True); print("all good" if not bad else f"{len(bad)} failed"); sys.exit(bool(bad))
