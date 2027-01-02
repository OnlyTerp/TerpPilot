"""A long text arrives whole and once: line breaks where they belong, and the rest of it when he goes to another window meanwhile.
    python lab/carried_test.py           Windows' own box is played, and a browser that gives letters to no box once he has left it"""
import time, contextlib, sys, types
from pathlib import Path
from unittest.mock import patch
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import deaf, page, pilot
good = []


def check(name, saw, want):
    good.append(saw == want); print("PASS" if good[-1] else "FAIL", name, "" if good[-1] else f"| saw {str(saw)[:400]!r}, wanted {str(want)[:400]!r}", flush=True)


class Box:
    """Windows' own text box, as far as typing goes. The driver hands it letters as letters, and the line break as a key: what Windows makes of that comes in behind the letters that still wait."""
    def __init__(self, takes=True): self.text, self.takes, self.cursor, self.calls, self.at = "", takes, 7, 0, None
    def SendMessageTimeoutW(self, h, message, x, *_): self.text += chr(x) if self.takes else ""; return 1
    IsWindowEnabled = staticmethod(lambda h: True)
    def driver(self, window, tool, text, **_):
        late, out = "", ""
        for i, ch in enumerate(text):
            if ch in "\r\n\t": late += ch
            else:
                out += ch
                if late and (len(out) % 6 == 0): out, late = out + late, ""
        self.calls += 1; self.text += out + late; return dict(ok=True, ms=1, text="", back=None)


TEXT = "[1] night ship Köln, “it's” 🙂.\n\t[2] wood and a lamp.\n\n[3] " + "sea harbor letters " * 30 + "\n- the end"


def typed(box, text, halt=None, known=True):
    """What pilot.type_out() makes of it."""
    p = types.SimpleNamespace(send=box.driver, check=halt or (lambda: None), knob=pilot.TerpPilot.knob); real = getattr(deaf, "gaming")
    more = dict(box=lambda h: 7 if known else None) if hasattr(deaf, "box") else {}
    with patch.multiple(deaf, u=box, knobs=types.SimpleNamespace(send=lambda h, m, **k: len(box.text), children=lambda h: [], COMError=OSError), way=lambda h, w: None, **more), \
            patch.multiple(deaf.chords, focus=lambda h: box.cursor, awake=lambda h: True), patch.object(pilot.native, "kind", lambda h: "Notepad"), patch.object(real, "closed", lambda h: ""):
        return pilot.TerpPilot.type_out(p, types.SimpleNamespace(at=dict(window_id=5)), text)


def notepad():
    b = Box(); r = typed(b, TEXT); units = b.text.encode("utf-16-le", "surrogatepass").decode("utf-16-le").replace("\r", "\n")
    check("every line break is where it belongs, and nothing comes twice", (r["ok"], units), (True, TEXT))
    b = Box(takes=False); r = typed(b, "Hello there."); check("a box that takes nothing that way gets it from the driver, once", (r["ok"], b.calls, b.text), (True, 1, "Hello there."))
    b = Box(); r = typed(b, "Hello there.", known=False); check("so does a window without such a box", (r["ok"], b.calls), (True, 1))
    b = Box(); asked = []
    def halt():
        asked.append(1)
        if len(b.text) > 100: raise ZeroDivisionError
    with contextlib.suppress(ZeroDivisionError): typed(b, TEXT, halt)
    check("a stop holds within sixteen letters", 100 < len(b.text) <= 118, True)
    b = Box()
    def leaves():
        if len(b.text) > 40: b.cursor = 8
    r = typed(b, TEXT, leaves); check("he clicks into another box of that window: it stops there and says so", (r["ok"], "another box" in r["text"], len(b.text) < 80), (False, True, True))


class Editor(Box):
    """The completion list of a Scintilla editor takes Enter and Tab instead of beginning a line or putting in the tab."""
    doc, readonly, suggesting = 1, False, False

    def send(self, h, message, **_):
        if message == 2101:
            self.suggesting = False
        elif message in (2327, 2329) and not self.suggesting:
            self.text += "\t" if message == 2327 else "\n"
        return {2140: self.readonly, 2357: self.doc}.get(message, len(self.text))

    def SendMessageTimeoutW(self, h, message, x, *_):
        self.suggesting = True
        return super().SendMessageTimeoutW(h, message, x)

    def type(self, text, check=lambda: None):
        p = types.SimpleNamespace(send=self.driver, check=check, knob=pilot.TerpPilot.knob)
        with patch.multiple(deaf, u=self, way=lambda h, w: None), patch.object(deaf.knobs, "send", self.send), \
                patch.multiple(deaf.chords, focus=lambda h: self.cursor, awake=lambda h: True), patch.object(pilot.native, "kind", lambda h: "Scintilla" if h == 7 else "Editor"), patch.object(deaf.gaming, "closed", lambda h: ""):
            return pilot.TerpPilot.type_out(p, types.SimpleNamespace(at=dict(window_id=5)), text)


def editor():
    b = Editor()
    want = "harbor\twords\r\nharbor\n" * 235 + "end"
    r = b.type(want)
    check("a completion offered at a line break or tab does not eat it, even after 4096 letters", (r["ok"], b.text), (True, want.replace("\r\n", "\n")))
    b = Editor(); b.readonly = True
    check("a read-only editor is left alone", (b.type("no")["ok"], b.text), (False, ""))
    b = Editor()

    def changed():
        if len(b.text) >= 30: b.doc = 2
    r = b.type(want, changed)
    check("another file in the same editor gets none of it", (r["ok"], 30 <= len(b.text) < 46), (False, True))


class Chrome:
    """He leaves this window right before letter number `leaves`. From then on it gives letters to no box, until it is told that it is in front."""
    def __init__(self, leaves, back=None, same=False, key=None, tab=None, tells="title"):
        self.leaves, self.back, self.same, self.key, self.tab, self.tells = leaves, back, same, key, tab, tells; self.text, self.astray, self.front, self.told, self.n, self.said, self.heard = "", "", True, False, 0, [], 8
    def SendMessageTimeoutW(self, h, message, x, *_):
        if message == 6: self.told = bool(x); self.said.append(x)
        if message == 0x102:
            if self.n == self.leaves: self.front = self.told = False
            if self.n == self.back: self.front = True
            if self.away(): self.astray += chr(x)
            elif self.front or self.told: self.text += chr(x)
            self.n += 1
        return 1
    def IsWindowVisible(self, h): return not (self.tells == "pane" and self.away())
    def away(self): return self.tab is not None and self.n >= self.tab
    def SendNotifyMessageW(self, h, message, x, *_): self.said.append(x)
    def GetAsyncKeyState(self, k): return 1 if k == 0x54 and self.key is not None and self.n == self.key and self.heard < 10 else 0
    def GetLastInputInfo(self, info):
        info[1] = 8 if self.key is None or self.n < self.key else 9; self.heard = info[1] + (self.heard >= 9); return 1
    GetCursorPos = staticmethod(lambda p: 1)
    GetForegroundWindow = lambda s: 5 if s.front else 9 if s.same else 8
    GetWindowThreadProcessId = staticmethod(lambda h, p: 1 if getattr(h, "value", h) in (5, 9) else 2)


def browser(leaves=-1, text="the lamp keeper wrote letters to the harbor", box=True, **more):
    c, proven = Chrome(leaves, **more), []
    whole = types.SimpleNamespace(DocumentRange=types.SimpleNamespace(GetText=lambda n: c.text)); el = types.SimpleNamespace(GetCurrentPropertyValue=lambda p: c.text, GetCurrentPattern=lambda p: types.SimpleNamespace(QueryInterface=lambda i: whole)); seat = type("Seat", (), dict(CurrentHasKeyboardFocus=property(lambda s: not c.away())))()
    class Tab(page.Page):
        fox = False
        def __init__(self): self.at = dict(window_id=5)
        stir = lambda s: None; aimed = lambda s: None; hears = lambda s, *a: True; in_front = lambda s: c.front; had_stop = lambda s: False
        held = lambda s, *a, **k: contextlib.nullcontext(True)
        def elsewhere_now(s, front): proven.append(c.n); s.seat = seat; return "You went to another tab" if c.away() else ""
    t = Tab(); why = ""
    with patch.object(page, "u", c), patch.object(page.time, "sleep", lambda s: None), patch.object(page.letgo, "pause", lambda s: None), patch.object(page.native, "since", lambda k, who: c.GetAsyncKeyState(k)), patch.object(page.native, "title", lambda h: "New Tab" if c.tells == "title" and c.away() else "Pad"), \
            patch.multiple(page, create=True, panes=lambda h: [70]):
        try:
            with t.goes_on(dict(el=el) if box else None) if hasattr(t, "goes_on") else contextlib.nullcontext():
                for i, line in enumerate(text.split("\n")):         # a line break is a key of its own
                    c.text += "\n" * (i > 0); t.chars(line)
        except page.Stop as e: why = str(e)
    return c, text, why, proven


def chrome():
    for n in (0, 1, 15, 22, 42):
        c, text, _, _ = browser(n); check(f"he goes to another window at letter {n}: all of it arrives, each letter once", c.text, text)
    song = "".join(f"\nLine {n} of the story about the lamp keeper and the sea" for n in range(1, 5))[1:]
    for n in (80, 113, 124, 165):
        c, text, _, _ = browser(n, song); check(f"  also when the lines are nearly the same, at letter {n}", c.text, text)
    c, text, _, _ = browser(12); check("the window is told that it is in front once, and that it is not when the text is there", c.said, [1, 0])
    c, text, _, _ = browser(); check("he stays: nothing is told", (c.text, c.said), (text, []))
    c, text, _, _ = browser(9, back=20); check("he comes back: the window is left alone after that", (c.text, c.said), (text, [1]))
    c, text, why, _ = browser(9, same=True); check("he goes to another window of the same browser, which has the same keyboard: it stops there and says so, and his letters stay his", ("another window of this browser" in why, c.text, c.said), (True, text[:9], []))
    long_ = "a lamp by the sea " * 180
    c, text, why, _ = browser(text=long_, tab=1546); check("another tab comes up, whoever opened it: not one letter lands there, and he hears how far it came", (c.astray, len(c.text), why), ("", 1546, "You went to another tab, so I stopped typing. About 1,500 letters are in the box."))
    c, text, why, _ = browser(text=long_, tab=1546, tells="pane"); check("  also one with the same title", (c.astray, len(c.text)), ("", 1546))
    c, text, why, _ = browser(text=long_, tab=1546, key=1546, tells=False); check("he presses a key that moves the cursor: it waits for that before the next letter", (c.astray, len(c.text)), ("", 1546))
    c, text, why, _ = browser(text=long_, tab=1546, tells=False); check("nothing tells of it at all: it is seen at the next piece", (len(c.astray) <= 8, len(c.text), "so I stopped typing" in why), (True, 1546, True))
    check("the long proof is taken now and then, the short one in between", 40 < len(browser(text=long_)[3]) < 70, True)
    c, text, why = browser(key=9)[:3]; check("he presses a key, and the cursor stays: it goes on", (c.text, why), (text, ""))
    said = lambda n, there="x" * 40: str(page.Left("The page changed", "x" * n, there)); check("what he hears of a few letters, of one, of none, and when the box is gone", (said(37), said(1), said(0), said(2230, None), said(37, "")),
        ("The page changed, so I stopped typing. 37 letters are in the box.", "The page changed, so I stopped typing. 1 letter is in the box.", "The page changed, so I stopped typing. I had not typed anything yet.",
         "The page changed, so I stopped typing. About 2,200 letters had been typed, and the box is gone.", "The page changed, so I stopped typing. 37 letters had been typed, and the box is gone."))
    def write(text, many): raise page.Left("You went to another tab", "x" * 3104, "x" * 3104)
    L = types.SimpleNamespace(check=lambda: None, listy=lambda *a: False); W = types.SimpleNamespace(value_of=lambda r: "", lines=lambda r: True, write=write)
    try: got = pilot.TerpPilot.on_page(L, dict(do="type", text="x"), W, dict(role="Edit", is_password=False))
    except pilot.small.Left as e: got = str(e)
    check("the request ends with that, and the brain is not asked what to say", got, "You went to another tab, so I stopped typing. About 3,100 letters are in the box.")


def fetched():
    """Wikipedia fetches the box that it puts in the place of its search only when that is pressed."""
    import time
    def typing(typed, comes):
        old, new = dict(id=1), dict(id=2); w = object.__new__(page.Page); w.__dict__.update(in_bar=False, doc=True, into=old, fed_in=typed, seat=None); t0 = time.perf_counter()
        at = types.SimpleNamespace(GetFocusedElement=lambda: "cursor", CompareElements=lambda a, b: False)
        with patch.multiple(page.Page, foremost=lambda s: True, behind_tab=lambda s: False, up_there=lambda s: False, lost=staticmethod(lambda r: r is old), kin=lambda s, a, b: True, has_in_it=staticmethod(lambda r: ""),
                            renewed=lambda s, r: new if comes is not None and time.perf_counter() - t0 > comes else r), patch.object(page, "client", lambda: at):
            new["el"] = old["el"] = "box"
            try: return w.prove(True) and w.into is new
            except page.Left as e: return str(e)
    check("nothing is typed yet, and the new box takes a second to come: it goes on in that one", typing("", 1), True)
    check("it never comes: he hears so", typing("", None), "The page took that box away, so I stopped typing. I had not typed anything yet.")
    check("with letters in the old one it does not wait", typing("squid", 1), "The page took that box away, so I stopped typing. 5 letters had been typed, and the box is gone.")


def clock():
    """Chrome's own box for a time has a field for the hours, one for the minutes and one for AM or PM, and goes to the next by itself after two digits."""
    import knobs
    def fields(leaves=99):
        """leaves: after so many digits he goes to another box. Gives what each one got, and what he hears."""
        order = ("h", "mi", "pm"); got, spot, n = dict(h="", mi="", pm=""), ["h"], [0]; w = object.__new__(page.Page)
        w.__dict__.update(at=dict(window_id=5), doc=True, in_bar=False, proves=True, tabs=[]); rows = {k: dict(id=k, el=k, label=k) for k in got}
        def one(x): w.prove(True); got[spot[0]] = got.get(spot[0], "") + x; w.fed_in += x; n[0] += 1
        def chars(text, sure=False):
            for x in text:
                one(x)
                if n[0] == leaves: spot[0] = "elsewhere"
                elif spot[0] in ("h", "mi") and len(got[spot[0]]) == 2: spot[0] = order[order.index(spot[0]) + 1]
        at = types.SimpleNamespace(GetFocusedElement=lambda: spot[0], CompareElements=lambda a, b: a == b)
        shows = lambda p, x: ("P" in got["pm"]) + 1 if x["id"] == "pm" else int(got[x["id"]] or 0)
        with patch.multiple(page.Page, foremost=lambda s: True, behind_tab=lambda s: False, up_there=lambda s: False, lost=staticmethod(lambda r: False), kin=lambda s, a, b: a == b,
                            has_in_it=staticmethod(lambda r: got[r["id"]]), fox=False, create=True), patch.object(page, "client", lambda: at), patch.object(page.letgo, "pause", lambda s: time.sleep(.01)), patch.object(knobs, "field", shows):
            w.chars, w.key, w.point, w.tap = chars, lambda name: one("P"), lambda r: (r["id"], 0), lambda x, y: spot.__setitem__(0, x)
            w.into, w.fed_in, w.seat, w.proven_at = rows["h"], "", None, 0
            try: knobs.fill(w, rows["h"], [(k, rows[k]) for k in order], "14:30")
            except (page.Left, ValueError) as e: return got, str(e)
        return got, ""
    check("a time: the cursor goes on to the minutes and to PM by itself, and that is not he who left", fields(), (dict(h="02", mi="30", pm="P"), ""))
    got, why = fields(3); check("he goes to another box in the middle of the minutes: it stops, and nothing lands there", ("so I stopped typing" in why, got), (True, dict(h="02", mi="3", pm="")))


def escape():
    """Windows tells only the first who asks that a key was pressed and let go. He presses Escape twice to stop everything, and typing must not be the one that hears it."""
    once = {}; asks = types.SimpleNamespace(GetAsyncKeyState=lambda k: once.pop(k, 0))
    with patch.object(page, "u", asks), patch.object(page.native, "u", asks):
        page.native.since(0x1B, "escape"); once[0x1B] = 1
        check("an Escape that is seen while a text is typed still counts as a stop", (page.held_keys(), page.native.since(0x1B, "escape") & 1), (True, 1))


def js_nested_watch():
    import importlib.util, json, tempfile
    spec = importlib.util.spec_from_file_location("addon_build_project_n24", Path(__file__).resolve().parents[1] / "addons/build/project.py")
    project = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(project)
    with tempfile.TemporaryDirectory() as tmp:
        fake_bin = str(Path(tmp) / "npm.exe")
        with patch.object(project, "which", lambda name, root: fake_bin):
            p1 = Path(tmp) / "only_watch"
            p1.mkdir()
            (p1 / "package.json").write_text(json.dumps(dict(scripts=dict(test="npm run unit", unit="vitest --watch"))), "utf-8")
            try:
                project.Looked(str(p1)).find("test")
                blocked = False
            except RuntimeError as e:
                blocked = "keeps watching" in str(e)
            check("js watch guard catches watching script called via another script", blocked, True)
            p2 = Path(tmp) / "has_ci"
            p2.mkdir()
            (p2 / "package.json").write_text(json.dumps(dict(scripts={"test": "npm run unit", "test:ci": "vitest run", "unit": "vitest --watch"})), "utf-8")
            cmd = project.Looked(str(p2)).find("test")
            check("js watch guard skips indirect watch script and picks test:ci", cmd.argv[-1], "test:ci")


notepad(); editor(); chrome(); clock(); escape(); fetched(); js_nested_watch()
print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
