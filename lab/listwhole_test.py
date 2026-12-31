"""Lines are put in another order as a whole or not at all: the writing is broken off on purpose after each step, and there is always the old text or the new one.

    python lab/listwhole_test.py plain                  the rules, and 500 made lists in a document that is only a stand-in. No window
    python lab/aside.py lab/listwhole_real_test.py      500 made lists each in Notepad, on a web page and, where it is, in LibreOffice Writer
"""
from here import LAB, ROOT
import contextlib, os, random, subprocess, sys, tempfile, time, types
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
if sys.platform != "win32": import native; native.k.GetUserDefaultUILanguage = lambda: 0x409          # for lab/elsewhere.py: the language of Windows
import office, pc, points, undo
SEEDS = [int(a) for a in sys.argv[1:] if a.isdigit()]          # only these lists on a page
good, WHAT = [], {a for a in sys.argv[1:] if not a.isdigit()} or {"plain"}
WORDS = "milk eggs bread butter rice tea salt soup jam honey flour Öl Äpfel 苹果 oat-milk".split()


def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


def made(seed):
    """A document with one list in it, and the same lines in another order."""
    r = random.Random(seed); n = r.randint(2, 7); kind = r.choice(("drawn", "- ", "1. ", "- [ ] ", ""))
    items = [" ".join(r.sample(WORDS, r.randint(1, 3))) for _ in range(n)]
    if r.random() < .2: items[-1] = items[0]            # the same line twice
    mark = lambda i: f"{i + 1}. " if kind == "1. " else "- [x] " if kind == "- [ ] " and r.random() < .5 else kind if kind != "drawn" else ""
    rows = [mark(i) + x for i, x in enumerate(items)]; new = rows[:]
    while new == rows and len(set(items)) > 1: r.shuffle(new)
    before, after = ["Shopping list", ""][:r.randint(0, 2)], ["", "Thank you, Ada"][:r.randint(0, 2)] * (r.random() < .8)
    want = points.moved(rows, new)
    return types.SimpleNamespace(kind=kind, before=before, rows=rows, after=after, new=new, old=before + rows + after, want=before + want + after)


class Doc:
    """What office.py asks of a document. broken: after so many writes the next one fails. stuck: and taking it back does nothing."""
    app = "Stand-in"
    def __init__(self, lines, drawn=()): self.t, self.points, self.writes, self.broken, self.stuck, self.off = list(lines), set(drawn), 0, None, False, 0
    def text(self): return list(self.t)
    def spread(self): return list(range(len(self.t)))
    def whole(self, r): return r
    def words(self, r): return self.t[r]
    def point(self, r): return ("list", 0, "\u2022") if r in self.points else None
    def plain(self, r): return ("as usual",)
    def nth(self, r): return r + 1
    def find(self, words): return [i for i, x in enumerate(self.t) if words in x]
    def change(self, r, words): self.rewrite(r, words)
    def rewrite(self, r, words):
        if self.broken is not None and self.writes == self.broken: raise RuntimeError("broken off on purpose")
        self.writes += 1; self.t[r + self.off] = words
    @contextlib.contextmanager
    def turn(self, title):
        was = self.t[:]
        try: yield
        except BaseException:
            if not self.stuck: self.t = was
            raise
    def kept(self): return self.t[:]


class Desk:
    """office.py's own way of doing a step, with this document in the window."""
    def __init__(self, doc, goal="sort this list alphabetically"):
        self.doc = doc; pilot = types.SimpleNamespace(goal=goal, past=undo.Past(), check=lambda: None, window=None)
        self.o = office.Office(types.SimpleNamespace(terppilot=pilot, approve=lambda *a: True)); self.o.ask = lambda window, f, *a, **k: f(doc); self.o.fits = lambda window: True
        self.window = types.SimpleNamespace(at=dict(window_id=0))
    def step(self, **k):
        try: return self.o.serve(dict(do="doc", **k), self.window)
        except Exception as e: return e


def plain():
    for said, yes in (("sort this list alphabetically", 1), ("put these in alphabetical order", 1), ("reverse the list", 1), ("swap milk and eggs", 1), ("move the last point to the top", 1), ("Sortiere das, a to z", 1), ("add milk to the list", 0), ("change eggs to milk", 0), ("make the title bold", 0)):
        check(f"{said!r}: {'another order' if yes else 'nothing about the order'}", points.ordered(said) == bool(yes))
    m = points.moved
    check("the numbers stay where they are, and the words move", m(["1. b", "2. a", "3. c"], ["a", "b", "c"]) == ["1. a", "2. b", "3. c"], m(["1. b", "2. a", "3. c"], ["a", "b", "c"]))
    check("a tick goes with its words", m(["- [x] b", "- [ ] a"], ["a", "b"]) == ["- [ ] a", "- [x] b"], m(["- [x] b", "- [ ] a"], ["a", "b"]))
    check("one line is missing, new, or there twice: no", [m(["a", "b"], x) for x in (["a"], ["a", "c"], ["a", "a"], ["a", "b", "b"])] == [None] * 4)
    check("a point under a point: no", m(["- a", "  - b"], ["b", "a"]) is None)
    w = undo.Whole.__new__(undo.Whole); w.old, w.step = "Shopping\n- butter\n- \u82f9\u679c", dict(value="Shopping\n- \u82f9\u679c\n- butter")
    check("half written: ours, also cut short or right against an old word", not any(map(w.his, ("Shopping\n- \u82f9\u679c\n- but", "Shopping\n- butter\n- \u82f9\u679cShopping\n- \u82f9", "Shop"))), [w.his(x) for x in ("Shopping\n- butter\n- \u82f9\u679cShopping\n- \u82f9",)])
    check("  and a word he typed is his", all(map(w.his, ("Shopping\n- butter\n- honey", "Shopping and more\n- but", "Shopping\n- butterscotch"))), [w.his(x) for x in ("Shopping\n- butter\n- honey", "Shopping and more\n- but", "Shopping\n- butterscotch")])
    his_own()
    kinds, worst = {"old": 0, "new": 0}, []
    for seed in range(500):
        x = made(seed); drawn = range(len(x.before), len(x.before) + len(x.rows)) if x.kind == "drawn" else ()
        steps = sum(a != b for a, b in zip(x.old, x.want))
        for n in [None, *range(steps)]:
            d = Doc(x.old, drawn); d.broken = n; said = Desk(d).step(order=x.new)
            if n is None and (d.t != x.want or not isinstance(said, str)) or n is not None and (d.t != x.old or not isinstance(said, Exception)): worst.append((seed, n, str(said), d.t))
            kinds["new" if d.t == x.want else "old"] += 1
    check(f"500 lists, broken off after each step: {kinds['new']} times the new order, {kinds['old']} times the old text, never a mixture", not worst and kinds["old"] > 500, worst[:3])
    d = Doc(["b", "c", "a"]); d.broken, d.stuck = 1, True; said = Desk(d).step(order=["a", "b", "c"])
    check("taking it back fails as well: he is told that the text is not as it was", isinstance(said, Exception) and "not as it was" in str(said), said)
    d = Doc(["b", "c", "a"]); d.off = -1; said = Desk(d).step(order=["a", "b", "c"]); check("the words land on other lines: old text, and it is said", d.t == ["b", "c", "a"] and isinstance(said, Exception), (d.t, said))
    LIST = ["To do", "pears", "apples", "figs", "Bye"]
    for what, step in (("the first of several steps", dict(change="pears", to="apples")), ("a point becomes the whole list", dict(change="pears", to="apples\nfigs\npears")), ("a point is taken out to be written elsewhere", dict(change="pears", to="")), ("a point is written a second time", dict(add="pears", after="figs"))):
        d = Doc(LIST); said = Desk(d).step(**step); check(f"line by line, {what}: not begun", d.t == LIST and "order" in str(said) and isinstance(said, Exception), (d.t, said))
    d = Doc(LIST); said = Desk(d).step(change="pears\napples\nfigs", to="apples\nfigs\npears"); check("the lines of the list as one change: all at once", d.t == ["To do", "apples", "figs", "pears", "Bye"], (d.t, said))
    d = Doc(LIST); said = Desk(d, "swap pears and figs").step(order=["figs", "apples", "pears"]); check("two lines change places", d.t == ["To do", "figs", "apples", "pears", "Bye"], (d.t, said))
    d = Doc(LIST, (1, 2, 3)); said = Desk(d).step(order=["apples", "pears"]); check("one line of the list is forgotten: nothing, and it is named", d.t == LIST and "figs" in str(said), (d.t, said))
    d = Doc(LIST, (1, 2, 3)); d.plain = lambda r: ("bold",) if r == 0 else ("as usual",); said = Desk(d).step(order=["To do", "apples", "figs", "pears", "Bye"]); check("the title and the last line are given along and stay where they are: only the list is put in order", d.t == ["To do", "apples", "figs", "pears", "Bye"], (d.t, said))
    d = Doc(LIST, (1, 2, 3)); said = Desk(d).step(order=["pears", "To do", "apples", "figs"]); check("the title would come into the list: nothing", d.t == LIST and isinstance(said, Exception), (d.t, said))
    for order, says in ((["figs", "pears", "appels"], "reads 'appels'"), (["figs", "pears"], "'apples' stands between"), (["figs", "pears", "apples", "apples"], "more or less often")): d = Doc(LIST); said = Desk(d).step(order=order); check(f"an order that does not fit, {says}: nothing, and what does not fit is named", d.t == LIST and says in str(said), (d.t, said))
    d = Doc(LIST); d.plain = lambda r: (r,); said = Desk(d).step(order=["apples", "figs", "pears"]); check("lines that look different: nothing, and it is said", d.t == LIST and "look of their own" in str(said), said)
    d = Doc(LIST); said = Desk(d, "change pears to apples").step(change="pears", to="apples"); check("he says himself that a line is to be like another one: done", d.t[1] == "apples", (d.t, said))
    d = Doc(LIST); said = Desk(d, "remove pears and sort the rest").step(change="pears", to=""); check("he wants a line out: that is no step of the sorting", d.t[1] == "", (d.t, said))


def his_own():
    """He takes a line out of a box while a step that writes there is on its way."""
    import ctypes
    old, new, cut, box = "milk\nbread\nsecret\neggs", "bread\neggs\nmilk\nsecret", "milk\nbread\neggs", [""]
    class Window:
        app, title, url = "notepad.exe", "list - Notepad", ""; at = dict(window_id=ctypes.windll.user32.GetDesktopWindow(), pid=1); rows = {}
        def read(self): self.rows = {1: dict(role="Edit", label="Text Editor", value=box[0], automation_id="15")}; return self
        def lines(self, row): return True
    me = Me(); me.activity = types.SimpleNamespace(n=0, mark=lambda h: (me.activity.n, 0.0)); me.put = lambda step, window, text: box.__setitem__(0, text); step = dict(do="set", id=1, value=new); kind = undo.native.kind; undo.native.kind = lambda h: "Notepad"
    def go(begun, *after):
        box[0] = old; W = Window().read(); me.activity.n = 0
        def write():
            for text, his in after: box[0] = text; me.activity.n += his
            raise RuntimeError("refused")
        return broken(me, step, W, write, begun), box[0]
    try:
        said, now = go(False, (cut, True)); check("he takes a line out before we wrote anything: it stays out, and nothing is said about it", (said, now) == ("refused", cut), (said, now))
        said, now = go(True, (cut, True)); check("he takes a line out while we write: it stays out, and he is told to look", now == cut and said == undo.Whole.LEFT, (said, now))
        said, now = go(True, ("bread\neg", False)); check("ours broke off halfway: the old text is back", (said, now) == ("His text is back as it was", old), (said, now))
        said, now = go(True, ("bread\neg", True)); check("ours broke off halfway and he used the window: nothing is touched, and he is told", now == "bread\neg" and said == undo.Whole.LEFT, (said, now))
    finally: undo.native.kind = kind
    no_keys()
    import pilot
    class T(pilot.TerpPilot):
        def __init__(self): self.bars = types.SimpleNamespace(leaving=None, is_out=None)
    class Back:
        def __init__(self, *a): pass
        def back(self): return "His text is back as it was"
    def _act(self, *a, **k): raise self.e
    real, undo.Whole, act, pilot.TerpPilot._act = undo.Whole, Back, pilot.TerpPilot._act, _act
    try:
        for e in (pilot.Changed("The page changed", dict(do="set", id=7)), pilot.Stop("no"), pilot.His("admin"), pilot.UserInput("you typed")):
            t = T(); t.e = e
            try: t.act({}, None); got = None
            except pilot.Stop as x: got = x
            check(f"{type(e).__name__} stays the same one, with its words and all it carries", got is e and str(got).endswith("His text is back as it was") and getattr(got, "step", {"id": 7})["id"] == 7, repr(got))
    finally: undo.Whole, pilot.TerpPilot._act = real, act


def no_keys():
    """In a page: his text goes back all at once or not at all, never by keys, and never over anything he did meanwhile."""
    import ctypes
    old, half, new = "milk\nbread\nsecret\neggs", "bread\neg", "bread\neggs\nmilk\nsecret"; left, back = undo.Whole.LEFT, "His text is back as it was"; bad, ends = [], {}
    class Window:
        app, title, url, fox, tap = "chrome.exe", "Notes", "https://notes.test/", False, None; at = dict(window_id=ctypes.windll.user32.GetDesktopWindow(), pid=1)
        def __init__(self, plain, refuses): self.text, self.keys, self.puts, self.refuses = old, [], 0, refuses; self.rows = {1: dict(role="Edit", label="Note", id=1, web=True, value=old, plain=plain)}; self.key = self.chord = self.set = self.keys.append
        def read(self): return self
        def value_of(self, row): return self.text
        def put(self, row, text):
            self.puts += 1
            if self.refuses: raise RuntimeError("it did not take the text")
            self.text = text
    keep = undo.native.kind, undo.full, undo.find, undo.until, undo.letgo.pause; undo.native.kind, undo.full, undo.find, undo.until = lambda h: "Chrome", lambda w, r: w.text, lambda w, r, i, u: (1, w.rows[1]), lambda f, wait, every=0: bool(f())
    his = {"nothing": None, "types": lambda t: t + " number 8826", "pastes": lambda t: "Completed draft\nInvoice paid on Monday", "cuts": lambda t: "bread", "types a word of the list": lambda t: t + " milk", "takes it back": lambda t: old}
    try:
        for plain in (False, True):
            for refuses in (False, True):
                for what, does in his.items():
                    for when in range(4 if does else 1):          # 0: before we are asked to put it back, 1 and 2: while we wait, 3: right after it went back
                        me = Me(); me.activity = types.SimpleNamespace(n=0, mark=lambda h: (me.activity.n, 0.0)); w = Window(plain, refuses); n, wrote = [0], []
                        def act(): me.activity.n += 1; w.text = does(w.text); wrote.append(w.text)
                        def pause(s): n[0] += 1; n[0] == when and act()
                        undo.letgo.pause = pause; put = w.put
                        if when == 3: w.put = lambda row, text: (put(row, text), act())
                        def write(): w.text = half; when or not does or act(); raise RuntimeError("refused")
                        said = broken(me, dict(do="set", id=1, value=new), w, write); fine = not w.keys and not me.past.busy and (not wrote or w.text == wrote[-1])
                        fine = fine and (said in (back, "refused") and w.text == old or said == left and w.text != old or said.startswith("His text is back, and he") and w.text.startswith(old))
                        ends[said] = ends.get(said, 0) + 1
                        if not fine or w.puts and (plain or wrote and when != 3): bad.append((plain, refuses, what, when, said, w.text, w.keys, w.puts))
    finally: undo.native.kind, undo.full, undo.find, undo.until, undo.letgo.pause = keep
    check("a box of a page: no key is pressed to put his text back, nothing of his is written over, and what he hears is true", not bad, bad[:3])
    check("and where nobody touched it and it takes all of the text at once, his text is back", ends.get(back, 0) > 1 and ends[left] > 20 and set(ends) == {back, left, "refused", "His text is back, and he has written in it since"}, ends)


def writer():
    argv, sys.argv = sys.argv, sys.argv[:1]; import office_test as T; sys.argv = argv
    if not (exe := T.SOFFICE): return print("SKIP  no LibreOffice here, so nothing was tried in Writer")
    p = subprocess.Popen([exe, f"-env:UserInstallation=file:///{Path(tempfile.mkdtemp()).as_posix()}/profile", "--nologo", "--norestore", "--writer"])
    try:
        d = T.Desk(T.window("SALFRAME", "Writer", 90)); time.sleep(2); d.host.terppilot.goal = "sort this list alphabetically"; Real, worst, seen = office.Writer, [], {"old": 0, "new": 0}; real = Real.rewrite; left = [None]
        def rewrite(self, r, words):
            if left[0] == 0: raise RuntimeError("broken off on purpose")
            real(self, r, words); left[0] = left[0] and left[0] - 1
        def fill(x):
            def go(a):
                body = a.doc.getText(); body.setString(""); cur = body.createTextCursor(); cur.NumberingStyleName = ""
                body.insertString(cur, "\r".join(x.old), False); spots = a.spread()
                for i, r in enumerate(spots):
                    q = a.whole(r); q.NumberingStyleName = "List 1" if x.kind == "drawn" and len(x.before) <= i < len(x.before) + len(x.rows) else ""
            d.app(go)
        text = lambda: d.app(lambda a: (a.text(), [bool(a.point(r)) for r in a.spread()]))
        Real.rewrite = rewrite; began = time.perf_counter()
        for seed in range(500):
            x = made(seed); steps = sum(a != b for a, b in zip(x.old, x.want)); left[0] = None if seed % 4 == 0 else (seed // 4) % max(1, steps)
            fill(x); old, how = text(); broken = left[0] is not None
            try: said = d.doc(order=x.new)
            except Exception as e: said = e
            now, looks = text(); left[0] = None
            fine = now == (old if broken and steps else x.want) and looks == how and isinstance(said, Exception) == bool(broken and steps)
            seen["new" if now == x.want and steps else "old"] += 1
            if not fine: worst.append((seed, x.kind, str(said), old, now, x.want))
        check(f"Writer: 500 lists, three of four broken off: {seen['new']} new, {seen['old']} old, never a mixture ({time.perf_counter() - began:.0f} s)", not worst, worst[:2])
        x = made(3); fill(x); old = text(); d.doc(order=x.new); d.undo(); check("Writer: undo brings the old order back", text() == old, text())
        fill(x); d.app(lambda a: setattr(a.whole(a.spread()[len(x.before)]), "CharWeight", 150.0)); old = text()
        try: said = d.doc(order=x.new)
        except pc.Trouble as e: said = str(e)
        check("Writer: one line is bold: nothing is changed, and it is said", text() == old and "look of their own" in said, said)
    finally:
        import psutil
        me = psutil.Process(p.pid) if psutil.pid_exists(p.pid) else None
        for q in (me.children(recursive=True) + [me]) if me else []:
            with contextlib.suppress(psutil.Error): q.kill()


class Me:
    """The planner as far as undo.Whole sees it."""
    def __init__(self): self.past, self.halted, self.keys = undo.Past(), False, 0
    def check(self): pass


def broken(me, step, window, write, begun=True):
    """What pilot.act does around a step. Gives what he hears. begun: pilot.writing() was called."""
    me.past.begin(); whole = undo.Whole(me, step, window); done = undo.about(me, step, window, window.rows[step["id"]])
    begun and whole.begins()
    try: write()
    except Exception as e: done(None); return whole.back() or str(e)
    done(step); return "written"


def notepad():
    import ctypes, native
    from ctypes import wintypes as w
    u = ctypes.windll.user32; u.SendMessageW.argtypes = [w.HWND, w.UINT, ctypes.c_void_p, ctypes.c_void_p]; u.FindWindowExW.restype = w.HWND
    p = subprocess.Popen(["notepad.exe"]); end = time.time() + 20; top = edit = None
    while time.time() < end and not edit:
        time.sleep(.2); top = next((h for h, owner, _ in native.titles() if native.kind(h) == "Notepad"), None); edit = top and (u.FindWindowExW(top, None, "Edit", None) or u.FindWindowExW(top, None, "RichEditD2DPT", None))
    if not edit: return check("Notepad came up", False)
    def put(text): b = ctypes.create_unicode_buffer(text.replace("\n", "\r\n")); u.SendMessageW(edit, 0xC, None, ctypes.addressof(b))
    def get(): n = u.SendMessageW(edit, 0xE, None, None); b = ctypes.create_unicode_buffer(n + 2); u.SendMessageW(edit, 0xD, n + 1, ctypes.addressof(b)); return b.value.replace("\r\n", "\n").replace("\r", "\n")
    class Window:
        app, title, url = "notepad.exe", "Untitled - Notepad", ""; at = dict(window_id=top, pid=p.pid); rows = {}
        def read(self): self.rows = {1: dict(role="Edit", label="Text Editor", value=get(), automation_id="15")}; return self
        def lines(self, row): return True
    try:
        W, me, worst, seen = Window(), Me(), [], {"old": 0, "new": 0}; me.put = lambda step, window, text: put(text)
        for seed in range(500):
            x = made(seed); old, new = "\n".join(x.old), "\n".join(x.want); put(old); W.read(); n = seed % (len(x.want) + 1); lines = x.want
            def write():
                for i in range(len(lines)):          # as a text that is still being written: always longer
                    if i == n and seed % 3: raise RuntimeError("broken off on purpose")
                    put("\n".join(lines[:i + 1] + (x.old[i + 1:] if seed % 2 else [])))
            me.halted = seed % 5 == 1; said = broken(me, dict(do="set", id=1, value=new), W, write); now = get()
            right = new if said == "written" else old; seen["new" if said == "written" else "old"] += 1
            if now.rstrip("\n") != right.rstrip("\n") or me.halted != (seed % 5 == 1) or me.past.busy: worst.append((seed, said, now, right))
        check(f"Notepad: 500 lists broken off after each line: {seen['new']} new, {seen['old']} old, never a mixture", not worst, worst[:2])
        me.halted = False; put("b\na\nc"); W.read()
        def his(): put("a\nb and what he typed himself"); raise RuntimeError("he was typing")
        said = broken(me, dict(do="set", id=1, value="a\nb\nc"), W, his); check("Notepad: he typed there meanwhile: his words stay, and he is told", "typed himself" in get() and said == undo.Whole.LEFT, (said, get()))
        me.put = lambda *a: None; put("b\na\nc"); W.read()
        def half(): put("a\na\nc"); raise RuntimeError("broken")
        said = broken(me, dict(do="set", id=1, value="a\nb\nc"), W, half); check("Notepad: it cannot be put back: he is told", said == undo.Whole.LEFT, said)
    finally: p.kill()


PAGE = """<!doctype html><meta charset=utf-8><title>Lists</title><style>body{font:14px system-ui}textarea,div{width:500px;height:260px;border:1px solid;overflow:auto;white-space:pre-wrap}</style>
<textarea aria-label="Note"></textarea><div contenteditable role=textbox aria-multiline=true aria-label="Editor"></div>"""


def web():
    import json, lab_chrome as lc, page
    from hands import Hands
    file = Path(tempfile.mkdtemp()) / "lists.html"; file.write_text(PAGE, "utf-8"); h = Hands("listwhole"); tab = None
    try:
        pid, hwnd = lc.reuse(h, file.as_uri()); time.sleep(1); tab = lc.Tab(next(p for p in lc.pages() if "lists.html" in p["url"])["webSocketDebuggerUrl"]); P = page.Page(h, pid, hwnd); real = page.Page.chars; left, me = [None], Me()
        def chars(self, text, *a, **k):
            if left[0] is None: return real(self, text, *a, **k)
            if left[0] < len(text): n, left[0] = left[0], None; n and real(self, text[:n], *a, **k); raise page.Stop("broken off on purpose")
            left[0] -= len(text); return real(self, text, *a, **k)
        page.Page.chars = chars; row = lambda name: next(r for r in P.read().body if r["role"] == "Edit" and r["label"] == name)
        for name, box, count in (("Editor", "document.querySelector('div')", 250), ("Note", "document.querySelector('textarea')", 250)):
            show = lambda: tab.js(f"{box}.value??{box}.innerText").rstrip("\n"); worst, seen, began = [], {"old": 0, "new": 0}, time.perf_counter()
            for seed in SEEDS or range(count):
                x = made(seed); old, new = "\n".join(x.old).strip("\n"), "\n".join(x.want).strip("\n")
                if name == "Editor" and "\n\n" in old: old, new = old.replace("\n\n", "\n"), new.replace("\n\n", "\n")
                tab.js(f"{box}.value!==undefined?{box}.value={json.dumps(old)}:{box}.innerText={json.dumps(old)}"); end = time.time() + 3
                while undo.lines_of(undo.full(P, r := row(name))).strip("\n") != old and time.time() < end: time.sleep(.03)          # what a script puts into a page is told to other programs a moment later
                left[0] = None if seed % 4 == 0 else seed * 7 % max(1, len(new))
                said = broken(me, dict(do="set", id=r["id"], value=new), P, lambda: P.set(r, new)); left[0] = None; now = show(); right = new if said == "written" else old; seen["new" if said == "written" else "old"] += 1
                if now != right and (name == "Note" or said != undo.Whole.LEFT): worst.append((seed, said, now, right))
            check(f"web, {name}: {len(SEEDS) or count} lists, three of four broken off within the typing: {seen['new']} new, {seen['old']} broken off, never a mixture without a word about it ({time.perf_counter() - began:.0f} s)", not worst, (len(worst), worst[:2]))
    finally:
        tab and tab.close(); h.close(); lc.stop()


def run(*names):
    for name in names:
        if name == "plain" or "all" in WHAT or not WHAT & {"writer", "boxes", "notepad", "web"} or name in WHAT: globals()[name]()
    print(f"{sum(good)}/{len(good)}"); sys.stdout.flush(); os._exit(0 if good and all(good) else 1)


if __name__ == "__main__": run("plain")
