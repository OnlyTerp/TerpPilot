"""A small Windows for a whole working day: windows, controls, keys, mouse, clipboard, sound and the driver, played where a program meets the system and nowhere higher.

lab/elsewhere plays a PC with no window open. This puts windows on it. What stands above that line is the program's own: how it finds a window, reads a page, presses, types and looks
whether it worked. So the same day can be put to any version, and nothing here knows which one it is. What is asked for and not known here still raises "needs Windows" and is
written down: the page of a run says how often that came up, because there the stand-in failed and not the program.

    Node    one control, as accessibility tells of it        App    one window, with what its program does with keys and presses (the programs: apps.py)
    Desk    all of it: order of the windows, who has the keyboard, the clipboard, the volume
"""
import base64, contextlib, ctypes as c, io, itertools, json, os, re, socket, threading, time
import windows
from windows import COMError, KNOWN, Function, hold, number, thing
from ctypes import wintypes as w

LOCK = threading.RLock()
KINDS = dict(Button=50000, Calendar=50001, CheckBox=50002, ComboBox=50003, Edit=50004, Hyperlink=50005, Image=50006, ListItem=50007, List=50008, Menu=50009, MenuBar=50010, MenuItem=50011, ProgressBar=50012, RadioButton=50013,
             ScrollBar=50014, Slider=50015, Spinner=50016, StatusBar=50017, Tab=50018, TabItem=50019, Text=50020, ToolBar=50021, Tree=50023, TreeItem=50024, Custom=50025, Group=50026, DataGrid=50028, DataItem=50029, Document=50030,
             SplitButton=50031, Window=50032, Pane=50033, Header=50034, HeaderItem=50035, Table=50036, TitleBar=50037)
HOLDS = {"Window", "Pane", "Document", "Group", "List", "Tree", "Table", "DataGrid", "Tab", "ToolBar", "MenuBar", "Menu", "StatusBar", "TitleBar", "Custom", "Header"}          # these only hold others and take no line of their own
WRITES = {"Edit", "ComboBox", "Spinner", "Document"}
GONE = -2147220991          # 0x80040201: that part of the window is not there any more
VK = dict(enter=13, tab=9, escape=27, esc=27, space=32, backspace=8, delete=46, up=38, down=40, left=37, right=39, pageup=33, page_up=33, pagedown=34, page_down=34, home=36, end=35, plus=187, minus=189, **{f"f{i}": 111 + i for i in range(1, 13)}, **{"return": 13})
NAMES = {v: k for k, v in VK.items() if k not in ("esc", "return", "page_up", "page_down")}
WIDTH, HEIGHT, LINE = 1920, 1080, 26


PLACES = {"code.exe": "Microsoft VS Code", "chrome.exe": "Google/Chrome/Application", "blender.exe": "Blender Foundation/Blender 4.5"}          # under Program Files: where their own installers put them, and where a program looks that wants to start one
def place(home, exe): return home / "Program Files" / PLACES.get(exe.lower(), re.sub(r"(?i)\.exe$", "", exe)) / exe


def gone(): return COMError(GONE, "An event was unable to invoke any of the subscribers", (None, None, None, 0, None))


class Node:
    """role, name, value as accessibility has them. do: what a press on it does; put: what a new text in it does; more: chosen, ticked, open, off (greyed out), secret, cls, auto, level, high, options."""
    def __init__(s, role, name="", value="", kids=(), key="", do=None, put=None, **more):
        s.role, s.name, s.value, s.kids, s.key, s.do, s.put, s.more, s.up, s.at, s.hidden = role, str(name), "" if value is None else str(value), [x for x in kids if x], key, do, put, more, None, (0, 0, 0, 0), False

    def get(s, name, other=None): return s.more.get(name, other)
    def walk(s):
        yield s
        for x in s.kids: yield from x.walk()
    writes = property(lambda s: bool(s.put) and s.role in WRITES)
    def words(s): return "\n".join(x.value if x.writes and x.value else x.name for x in s.walk() if (x.name or x.value) and (not x.kids or x.role in ("Hyperlink", "Button")))


def flat(kids):
    for x in kids:
        if x: yield x


class App:
    """One window. A program derives from it and gives frame() (its own bars) and body() (what scrolls)."""
    exe, cls, web, title, full, blank = "app.exe", "ApplicationWindow", False, "", True, False
    owner = None          # a dialog belongs to a window

    def __init__(s, desk, **more):
        s.desk, s.version, s.focus, s.caret, s.top, s.small, s.shown, s.old, s._tree = desk, 0, "", {}, 0, False, True, {}, None
        s.box = (60, 20, 60 + 1700, 20 + 1000)
        vars(s).update(more)
        s.pid, s.hwnd = desk.program(s.exe), next(desk.numbers)

    # ---- what a program says of itself
    def frame(s): return []
    def body(s): return []
    def url(s): return ""
    def say_title(s): return s.title
    def page_name(s): return s.say_title()

    def tree(s):
        """All of it as it is right now, with a place for each part."""
        with LOCK:
            if s._tree and s._tree[0] == s.version: return s._tree[1]
            inner = Node("Document", s.page_name(), s.url(), flat(s.body()), key="page", cls="Chrome_RenderWidgetHostHWND", readonly=True) if s.web else Node("Pane", "", "", flat(s.body()), key="inside")
            root = Node("Window", s.say_title(), "", [*flat(s.frame()), Node("Pane", "", "", [inner], key="pane") if s.web else inner], key="window", cls=s.cls)
            s.lay(root, inner); seen = {}
            for x in root.walk():
                for k in x.kids: k.up = x
                base = x.key or f"{x.role}|{x.name}"; seen[base] = n = seen.get(base, -1) + 1; x.id = base if x.key and not n else f"{base}#{n}"
            s._tree = s.version, root, {x.id: x for x in root.walk()}
            return root

    def lay(s, root, inner):
        """One control under the other, as wide as the window: enough for what is above, below, in view or scrolled out."""
        x0, y0, x1, y1 = s.box; bars = [k for k in root.kids if k.key != "pane" and k is not inner]; y = y0

        def put(n, y, clip, wide=(x0 + 8, x1 - 8)):
            if n.role in ("TabItem", "DataItem") and n.kids and all(k.role in ("Button", "CheckBox") and not k.kids for k in n.kids):          # small things at the edge of it: who clicks in its middle means itself
                n.at = wide[0], y, wide[1], y + LINE - 2; tab = n.role == "TabItem"
                for i, k in enumerate(n.kids): k.at = (wide[1] - 24 * (len(n.kids) - i), y + 3, wide[1] - 24 * (len(n.kids) - i - 1) - 2, y + 21) if tab else (wide[0] + 4 + 26 * i, y + 3, wide[0] + 28 + 26 * i, y + 21)
                n.hidden = bool(n.get("hidden")) or clip is not None and (n.at[3] <= clip[0] or n.at[1] >= clip[1])
                for k in n.kids: k.hidden = n.hidden
                return y + LINE
            if n.kids and n.role in HOLDS | {"TreeItem", "ListItem", "DataItem", "TabItem", "Hyperlink", "Button", "ComboBox", "Edit"}:
                begun, across = y, n.get("across") or n.role in ("Tab", "ToolBar", "MenuBar", "DataItem", "Header")
                if n.role not in HOLDS: y0_ = y
                if across:
                    part = max(60, (wide[1] - wide[0]) // max(1, len(n.kids))); ends = [put(k, y, clip, (wide[0] + i * part, wide[0] + (i + 1) * part - 4)) for i, k in enumerate(n.kids)]; y = max(ends, default=y + LINE)
                else:
                    if n.role not in HOLDS and n.role not in ("Hyperlink", "Button", "TabItem", "ListItem", "ComboBox", "Edit"): y += LINE
                    for k in n.kids: y = put(k, y, clip, (wide[0] + 6, wide[1]))
                y = max(y, begun + (LINE if n.role not in HOLDS else 0)); n.at = wide[0], begun, wide[1], y
            else:
                high = n.get("high") or LINE; n.at = wide[0], y, wide[1], y + high - 2; y += high
            n.hidden = bool(n.get("hidden")) or clip is not None and (n.at[3] <= clip[0] or n.at[1] >= clip[1]) and n.at[3] > n.at[1]
            return y
        for b in bars: y = put(b, y, None)
        area = (y + 4, y1 - 4); end = put(inner, area[0] - s.top, area); inner.at, inner.hidden, s.area, s.long = (x0, area[0], x1, area[1]), False, area, end + s.top - area[0]
        for k in root.kids:
            if k.key == "pane": k.at, k.hidden = inner.at, False
        root.at = s.box

    def node(s, id):
        s.tree(); return s._tree[2].get(id)

    def moved(s, seen=True):
        """Something in it is another one now. Windows tells whoever listens."""
        with LOCK: s.version += 1; s.desk.count += 1
        if seen: s.desk.tell(0x800E, s.hwnd)

    # ---- the hands
    def press(s, n, kind="left"):
        """A press on this control, however it was done."""
        s.desk.log(s, "press", n.name or n.role)
        if n.get("off"): return
        if n.get("canfocus", n.role in WRITES or n.role in ("Button", "Hyperlink", "ListItem", "TreeItem", "CheckBox", "RadioButton", "TabItem", "DataItem")): s.take(n.id)
        if n.writes: s.caret.pop(n.id, None); return s.moved()
        while n and not n.do: n = n.up
        if n: s.act(n.do)
        s.moved()

    def act(s, do): return do()

    def take(s, id):
        with LOCK: s.focus = id
        s.moved(); s.desk.tell(0x8005, s.hwnd)

    def cursor(s):
        n = s.node(s.focus); return n if n else None

    def write(s, n, value):
        with LOCK:
            if n.put(value) is False: return
        s.desk.log(s, "write", n.name, value[:200]); s.moved()

    def span(s, n):
        a, b = s.caret.get(n.id, (len(n.value),) * 2); return min(a, len(n.value)), min(b, len(n.value))

    def type(s, text):
        """Letters, to whatever has the cursor. Where nothing takes them they are lost, as on a PC."""
        for x in text if len(text) < 4 else [text]:
            n = s.cursor()
            if not n or not n.writes: s.letters(x); continue
            a, b = s.span(n); s.caret[n.id] = (a + len(x),) * 2; s.write(n, n.value[:a] + x + n.value[b:])

    def letters(s, text):
        for x in text: s.key(x.lower(), set())

    def key(s, name, held):
        """A key that is no letter in a box. held: of ctrl, shift, alt, win."""
        n, combo = s.cursor(), "+".join([*(m for m in ("ctrl", "shift", "alt", "win") if m in held), name])
        s.desk.log(s, "key", combo)
        if s.combo(combo) is not False: s.moved(); return
        if n and n.writes:
            a, b = s.span(n); v = n.value
            if combo == "ctrl+a": s.caret[n.id] = 0, len(v)
            elif combo in ("ctrl+c", "ctrl+x"):
                if a != b: s.desk.copy(v[a:b])
                if combo == "ctrl+x" and a != b: s.caret[n.id] = a, a; s.write(n, v[:a] + v[b:])
            elif combo == "ctrl+v": t = s.desk.pasted(); s.caret[n.id] = (a + len(t),) * 2; s.write(n, v[:a] + t + v[b:])
            elif combo == "backspace": a = a if a != b else max(0, a - 1); s.caret[n.id] = a, a; s.write(n, v[:a] + v[b:])
            elif combo == "ctrl+backspace": a = a if a != b else len(re.sub(r"\S*\s*$", "", v[:a])); s.caret[n.id] = a, a; s.write(n, v[:a] + v[b:])
            elif combo == "delete": b = b if a != b else min(len(v), b + 1); s.caret[n.id] = a, a; s.write(n, v[:a] + v[b:])
            elif combo in ("enter", "shift+enter") and (n.get("lines") or n.role == "Document"): s.caret[n.id] = a + 1, a + 1; s.write(n, v[:a] + "\n" + v[b:])
            elif combo == "enter": s.enter(n)
            elif combo == "ctrl+home": s.caret[n.id] = 0, 0
            elif combo == "ctrl+end": s.caret[n.id] = (len(v),) * 2
            elif combo == "home": i = v.rfind("\n", 0, a) + 1; s.caret[n.id] = i, i
            elif combo == "end": i = v.find("\n", b); i = len(v) if i < 0 else i; s.caret[n.id] = i, i
            elif combo == "shift+home": s.caret[n.id] = v.rfind("\n", 0, a) + 1, b
            elif combo == "shift+end": i = v.find("\n", b); s.caret[n.id] = a, len(v) if i < 0 else i
            elif combo in ("left", "right"): i = max(0, min(len(v), a + (1 if combo == "right" else -1))); s.caret[n.id] = i, i
            elif combo in ("up", "down"):
                rows, at = v.split("\n"), v.count("\n", 0, a); to = max(0, min(len(rows) - 1, at + (1 if combo == "down" else -1))); i = sum(len(r) + 1 for r in rows[:to]); s.caret[n.id] = i, i
            s.moved()
        elif combo in ("enter", "space") and n and n.role != "Document": s.press(n)
        if combo in ("tab", "shift+tab"):
            stops = [x for x in s.tree().walk() if not x.hidden and (x.writes or x.role in ("Button", "Hyperlink", "CheckBox", "ComboBox"))]
            if stops: at = next((i for i, x in enumerate(stops) if x.id == s.focus), -1); s.take(stops[(at + (1 if combo == "tab" else -1)) % len(stops)].id)
        elif combo in ("pagedown", "space") and not (n and n.writes): s.scroll(.85)
        elif combo in ("pageup", "shift+space") and not (n and n.writes): s.scroll(-.85)
        elif combo in ("end", "ctrl+end") and not (n and n.writes): s.scroll(1e6)
        elif combo in ("home", "ctrl+home") and not (n and n.writes): s.scroll(-1e6)

    def combo(s, combo):
        """What this program does with a shortcut. False: nothing."""
        return False

    def enter(s, n): s.act(n.get("sends")) if n.get("sends") else None

    def scroll(s, by):
        """By that part of what shows."""
        s.tree(); room = s.area[1] - s.area[0]; new = int(max(0, min(max(0, s.long - room), s.top + by * room)))
        if new != s.top: s.top = new; s.moved()

    def show(s, n):
        """Brings a control into view."""
        s.tree(); n = s.node(n.id) or n; room = s.area[1] - s.area[0]
        if n.at[3] <= s.area[0] + 4 or n.at[1] >= s.area[1] - 4: s.top = int(max(0, min(max(0, s.long - room), s.top + n.at[1] - s.area[0] - room // 2))); s.moved()

    def hit(s, x, y):
        """The smallest part at this spot of the screen."""
        best = None
        for n in s.tree().walk():
            if not n.hidden and n.at[0] <= x < n.at[2] and n.at[1] <= y < n.at[3] and n.role not in ("Window",): best = n
        return best

    def close(s): s.desk.shut(s)
    def menu(s, path): return False
    def dropped(s, a, b): return False

    def photo(s):
        """What a camera would see: plain boxes and words."""
        from PIL import Image, ImageDraw
        x0, y0, x1, y1 = s.box; image = Image.new("RGB", (x1 - x0, y1 - y0), "white"); d = ImageDraw.Draw(image)
        for n in s.tree().walk():
            if n.hidden or n.role in ("Window", "Pane", "Document") and n.kids: continue
            l, t, r, b = (v - o for v, o in zip(n.at, (x0, y0, x0, y0)))
            if n.role in ("Button", "Edit", "ComboBox", "TabItem", "CheckBox"): d.rectangle((l, t, r - 1, b - 1), outline="#888888")
            if not n.kids or n.role in ("Button", "Hyperlink", "TabItem", "ListItem"):
                for i, row in enumerate((n.name + (": " + n.value if n.value and n.role not in ("Hyperlink",) else "")).split("\n")[:max(1, (b - t) // 14)]): d.text((l + 4, t + 5 + 14 * i), row[:240], fill="black")
        return image


# ---- accessibility ------------------------------------------------------------------------------------
class Rect:
    def __init__(s, at): s.left, s.top, s.right, s.bottom = at


PROPS = {30000: "rid", 30001: "rect", 30002: "pid", 30003: "kind", 30005: "name", 30008: "focused", 30009: "canfocus", 30010: "enabled", 30011: "auto", 30012: "cls", 30018: "help", 30019: "secret", 30020: "handle", 30022: "off", 30024: "framework", 30028: "canfold", 30031: "canpress",
         30036: "canpick", 30040: "hastext", 30043: "hasvalue", 30041: "cantick", 30045: "value", 30046: "readonly", 30055: "deep", 30056: "share", 30058: "slides", 30070: "fold", 30079: "picked", 30086: "ticked", 30101: "aria", 30102: "ariaprops", 30103: "valid", 30149: "cantype",
         30157: "landmark", 30159: "about", 30173: "level", 30034: "canslide", 30030: "isgrid", 30029: "isgriditem", 30035: "canshow"}
SAYS = dict(Name="name", ControlType="kind", BoundingRectangle="rect", IsEnabled="enabled", IsOffscreen="off", AutomationId="auto", ClassName="cls", HasKeyboardFocus="focused", IsKeyboardFocusable="canfocus", IsPassword="secret", FrameworkId="framework", ProcessId="pid",
            AriaRole="aria", AriaProperties="ariaprops", NativeWindowHandle="handle", IsDataValidForForm="valid", LocalizedControlType="kindname", HelpText="help", ItemStatus="status", IsContentElement="yes", IsControlElement="yes", IsRequiredForForm="no", AcceleratorKey="none", AccessKey="none", Orientation="zero", Culture="zero")


class El:
    """One part of a window, as a program is given it: asked now it tells what is there now, and that it is gone when it is."""
    def __init__(s, app, id, kept=None, kids=None): s.app, s.id, s.kept, s.under = app, id, kept, kids
    def __bool__(s): return True
    def __eq__(s, o): return isinstance(o, El) and (s.app, s.id) == (o.app, o.id)
    def __hash__(s): return hash((s.app.hwnd, s.id))
    def QueryInterface(s, *a): return s

    @property
    def now(s):
        n = s.app.node(s.id) if s.app in s.app.desk.apps else None
        if n is None: raise gone()
        return n

    def ask(s, what):
        n, app, m = s.now, s.app, s.now.more
        if what == "rid": return (42, app.hwnd, app.desk.id_of(s.id))
        if what == "rect": return Rect(n.at)
        if what == "pid": return app.pid
        if what == "kind": return KINDS[n.role]
        if what == "kindname": return n.role.lower()
        if what == "name": return n.name
        if what == "focused": return app.focus == n.id
        if what == "canfocus": return bool(m.get("canfocus", n.writes or n.role in ("Button", "Hyperlink", "ListItem", "TreeItem", "CheckBox", "RadioButton", "TabItem", "DataItem", "ComboBox", "Document")))
        if what == "enabled": return not m.get("off")
        if what == "auto": return m.get("auto", "")
        if what == "cls": return m.get("cls", "")
        if what == "secret": return bool(m.get("secret"))
        if what == "off": return n.hidden or app.small
        if what == "framework": return "Chrome" if app.web else "Win32"
        if what == "handle": return app.hwnd if n.role == "Window" else 0
        if what == "canpress": return bool(n.do) and not n.writes
        if what == "canpick": return "chosen" in m or n.role in ("TabItem", "RadioButton")
        if what == "cantick": return "ticked" in m or n.role == "CheckBox"
        if what == "canfold": return "open" in m
        if what in ("hastext", ): return n.writes or n.role == "Document" or bool(m.get("term"))
        if what == "hasvalue": return n.writes or n.role in ("Hyperlink", "Document", "Slider", "ComboBox") or n.role == "DataItem" and bool(n.value)
        if what == "value": return n.value
        if what == "readonly": return not n.writes
        if what == "fold": return int(bool(m["open"])) if "open" in m else 3
        if what == "picked": return bool(m.get("chosen"))
        if what == "ticked": return int(bool(m["ticked"])) if "ticked" in m else 2
        if what == "aria": return m.get("aria") or {"Hyperlink": "link", "Edit": "textbox", "Text": "heading" if m.get("level") else ""}.get(n.role, n.role.lower())
        if what == "ariaprops": return ";".join(filter(None, (m.get("ariaprops", ""), "multiline=true" if m.get("lines") else "")))
        if what == "valid": return True
        if what == "cantype": return n.writes and n.role in ("Edit", "Document")
        if what == "landmark": return m.get("landmark", 0)
        if what == "about": return m.get("about", "")
        if what == "level": return 80050 + m["level"] if m.get("level") else 80050
        if what == "slides": return n.key in ("page", "inside") and app.long > app.area[1] - app.area[0]
        if what == "canslide": return n.key in ("page", "inside")
        if what == "deep": return 100.0 * app.top / max(1, app.long - (app.area[1] - app.area[0]))
        if what == "share": return min(100.0, 100.0 * (app.area[1] - app.area[0]) / max(1, app.long))
        if what == "canshow": return True
        if what in ("isgrid", "isgriditem"): return False
        if what in ("help", "status", "none"): return m.get("help", "") if what == "help" else ""
        if what == "yes": return True
        return 0 if what == "zero" else False

    def GetCurrentPropertyValue(s, p, *_):
        if p not in PROPS: windows.note("needs", f"accessibility property {p}"); return None
        x = s.ask(PROPS[p]); return x if p != 30001 else (x.left, x.top, x.right - x.left, x.bottom - x.top)
    GetCurrentPropertyValueEx = GetCurrentPropertyValue

    def GetCachedPropertyValue(s, p, *_):
        if s.kept is None or p not in PROPS: raise COMError(-2147467261, "not asked for", (None, None, None, 0, None))
        x = s.kept[PROPS[p]] if PROPS[p] in s.kept else s.ask(PROPS[p]); return x if p != 30001 else (x.left, x.top, x.right - x.left, x.bottom - x.top)

    def __getattr__(s, name):
        for word in ("Current", "Cached"):
            if name.startswith(word) and name[len(word):] in SAYS:
                what = SAYS[name[len(word):]]; return s.kept[what] if word == "Cached" and s.kept and what in s.kept else s.ask(what)
        if name.startswith("__"): raise AttributeError(name)
        raise windows.needs(f"IUIAutomationElement.{name}")

    def GetRuntimeId(s): return s.ask("rid")
    def SetFocus(s): s.app.take(s.now.id)
    def GetClickablePoint(s): n = s.now; return w.POINT((n.at[0] + n.at[2]) // 2, (n.at[1] + n.at[3]) // 2), 1

    # ---- what is under it
    def fresh(s, n, ask=None):
        e = El(s.app, n.id)
        if ask is not None: e.kept = {k: e.ask(k) for k in {*(PROPS[p] for p in ask.props if p in PROPS), "name", "kind", "enabled", "auto", "cls", "focused", "canfocus", "rect", "off", "value"}}
        return e

    def find(s, scope, rule, ask=None, most=None):
        out, top = [], s.now
        def go(n, deep):
            for k in n.kids:
                e = s.fresh(k)
                if rule.fits(e): out.append(s.fresh(k, ask))
                if most and len(out) >= most: return
                if deep: go(k, deep)
                if most and len(out) >= most: return
        with LOCK:
            if scope & 1 and rule.fits(s): out.append(s.fresh(top, ask))
            if scope & 6 and not (most and out): go(top, bool(scope & 4))
        return out

    def FindAll(s, scope, rule): return Many(s.find(scope, rule))
    def FindFirst(s, scope, rule): return next(iter(s.find(scope, rule, most=1)), None)
    def FindAllBuildCache(s, scope, rule, ask): return Many(s.find(scope, rule, ask))
    def FindFirstBuildCache(s, scope, rule, ask): return next(iter(s.find(scope, rule, ask, 1)), None)

    def BuildUpdatedCache(s, ask):
        with LOCK:
            e = s.fresh(s.now, ask)
            if ask.TreeScope & 6:
                def kids(n):
                    out = []
                    for k in n.kids:
                        x = s.fresh(k)
                        if ask.TreeFilter is None or ask.TreeFilter.fits(x): x = s.fresh(k, ask); x.under = kids(k); out.append(x)
                        else: out += kids(k)
                    return out
                e.under = kids(s.now)
            return e
    def GetCachedChildren(s): return Many(s.under) if s.under else None
    def GetCachedParent(s): return None

    def GetCurrentPattern(s, n):
        a = s.ask; has = {10000: lambda: a("canpress"), 10002: lambda: a("hasvalue"), 10003: lambda: s.now.role in ("Slider", "Spinner"), 10004: lambda: a("canslide"), 10005: lambda: a("canfold"), 10010: lambda: a("canpick"), 10014: lambda: a("hastext"), 10015: lambda: a("cantick"), 10017: lambda: True,
                          10018: lambda: bool(s.now.do) or a("hasvalue"), 10009: lambda: s.now.role == "Window"}.get(n, lambda: False)()
        return Pattern(s) if has else None
    GetCachedPattern = GetCurrentPattern


class Pattern:
    """Whatever this control can be told to do."""
    def __init__(s, el): s.el = el
    def QueryInterface(s, *a): return s
    def __getattr__(s, name):
        if name.startswith("__"): raise AttributeError(name)
        raise windows.needs(f"a pattern's {name}")
    def Invoke(s): s.el.app.press(s.el.now)
    DoDefaultAction = Toggle = Select = AddToSelection = Invoke
    def Expand(s): s.el.now.get("open") or s.el.app.press(s.el.now)
    def Collapse(s): s.el.now.get("open") and s.el.app.press(s.el.now)
    CurrentExpandCollapseState = property(lambda s: s.el.ask("fold"))
    CurrentToggleState = property(lambda s: s.el.ask("ticked"))
    CurrentIsSelected = property(lambda s: s.el.ask("picked"))
    CurrentValue = property(lambda s: s.el.ask("value"))
    CurrentIsReadOnly = property(lambda s: s.el.ask("readonly"))
    CurrentDefaultAction = property(lambda s: "Press" if s.el.now.do else "")
    CurrentName = property(lambda s: s.el.ask("name"))
    CurrentVerticallyScrollable = property(lambda s: s.el.ask("slides"))
    CurrentVerticalScrollPercent = property(lambda s: s.el.ask("deep"))
    CurrentVerticalViewSize = property(lambda s: s.el.ask("share"))
    CurrentHorizontallyScrollable = False
    CurrentHorizontalScrollPercent, CurrentHorizontalViewSize = -1.0, 100.0
    CurrentMinimum, CurrentMaximum, CurrentSmallChange, CurrentLargeChange = (property(lambda s, k=k, o=o: float(s.el.now.get(k, o))) for k, o in (("least", 0), ("most", 100), ("step", 1), ("leap", 10)))

    def SetValue(s, value):
        n = s.el.now
        if not n.put or n.get("off"): raise COMError(-2146233079, "Operation is not valid", (None, None, None, 0, None))
        s.el.app.write(n, str(value))
    def ScrollIntoView(s, *_): s.el.app.show(s.el.now)
    def Scroll(s, across, down): s.el.app.scroll({0: -.9, 1: -.1, 2: 0, 3: .9, 4: .1}.get(down, 0))
    def SetScrollPercent(s, across, down):
        a = s.el.app; a.tree(); a.scroll(-1e6); a.scroll(down / 100 * max(0, a.long - (a.area[1] - a.area[0])) / max(1, a.area[1] - a.area[0]))
    DocumentRange = property(lambda s: Range(s.el, 0, 1 << 30))
    SupportedTextSelection = 1
    def RangeFromChild(s, el):
        """The text of a control inside of this one."""
        said = Range.all_(el); before = 0
        def upto(n):
            nonlocal before
            if n.id == el.now.id: return True
            if not n.kids: before += len(n.words()); return False
            return any(upto(k) for k in n.kids)
        whole = Range.all_(s.el); upto(s.el.now); i = whole.find(said, max(0, before - len(said))) if said else -1; i = whole.find(said) if i < 0 else i
        return Range(s.el, i, i + len(said)) if i >= 0 and said else Range(el, 0, 1 << 30)
    def GetSelection(s): a, b = s.el.app.span(s.el.now) if s.el.now.writes or s.el.now.get("term") else (0, 0); return Many([Range(s.el, a, b)])
    def GetVisibleRanges(s): return Many([Range(s.el, 0, 1 << 30)])
    def Close(s): s.el.app.close()


class Range:
    """A piece of the text of one control."""
    def __init__(s, el, a, b): s.el, s.a, s.b = el, a, min(b, len(s.all_(el)))
    @staticmethod
    def all_(el): n = el.now; return n.value if n.writes or n.get("term") else n.words()
    text = property(lambda s: s.all_(s.el))
    def GetText(s, most=-1): t = s.text[s.a:s.b]; return t if most < 0 else t[:most]
    def Clone(s): return Range(s.el, s.a, s.b)
    def QueryInterface(s, *a): return s
    def Compare(s, o): return (s.a, s.b) == (o.a, o.b)
    def CompareEndpoints(s, mine, o, his): return (s.b if mine else s.a) - (o.b if his else o.a)
    def GetEnclosingElement(s): return s.el
    def GetChildren(s): return Many([])
    def GetBoundingRectangles(s): x = s.el.now.at; return (float(x[0]), float(x[1]), float(x[2] - x[0]), float(x[3] - x[1])) if s.b > s.a else ()
    def GetAttributeValue(s, *_): return None
    def ScrollIntoView(s, *_): s.el.app.show(s.el.now)
    def Select(s): s.el.app.caret[s.el.now.id] = s.a, s.b; s.el.app.moved()
    def put(s, end, at):
        at = max(0, min(at, len(s.text)))
        if end: s.b = at; s.a = min(s.a, at)
        else: s.a = at; s.b = max(s.b, at)
    def MoveEndpointByRange(s, mine, o, his): s.put(mine, o.b if his else o.a)

    def edges(s, unit):
        t = s.text
        if unit == 0: return list(range(len(t) + 1))
        if unit in (1, 5, 6): return [0, len(t)]
        rule = r"\b\w" if unit == 2 else r"(?m)^"
        return sorted({0, len(t), *(m.start() for m in re.finditer(rule, t))})
    def MoveEndpointByUnit(s, end, unit, n):
        at, e = s.b if end else s.a, s.edges(unit); import bisect
        i = bisect.bisect_left(e, at); j = max(0, min(len(e) - 1, i + n)); s.put(end, e[j]); return j - i
    def Move(s, unit, n):
        e = s.edges(unit); import bisect
        i = bisect.bisect_right(e, s.a) - 1; j = max(0, min(len(e) - 2, i + n)) if len(e) > 1 else 0; s.a = e[j]; s.b = e[min(j + 1, len(e) - 1)]; return j - i
    def ExpandToEnclosingUnit(s, unit):
        e = s.edges(unit); import bisect
        i = max(0, bisect.bisect_right(e, s.a) - 1); i -= i == len(e) - 1 and i > 0 and not (unit == 3 and s.text.endswith("\n"))          # behind the last letter it is still the last line
        s.a, s.b = e[i], e[min(i + 1, len(e) - 1)]
    def FindText(s, what, back=0, loose=0):
        t, x = (s.text[s.a:s.b].lower(), what.lower()) if loose else (s.text[s.a:s.b], what); i = t.rfind(x) if back else t.find(x)
        return Range(s.el, s.a + i, s.a + i + len(what)) if i >= 0 else None


class Many:
    def __init__(s, things): s.things, s.Length = list(things), len(things)
    def GetElement(s, i): return s.things[i]
    def QueryInterface(s, *a): return s
    def __bool__(s): return True


class Rule:
    def __init__(s, fits): s.fits = fits


class Ask:
    """What to fetch at once."""
    TreeScope, TreeFilter, AutomationElementMode = 1, None, 1
    def __init__(s): s.props = set()
    def AddProperty(s, p): s.props.add(p)
    def AddPattern(s, p): pass
    def Clone(s): x = Ask(); vars(x).update(vars(s), props=set(s.props)); return x


class Walker:
    def __init__(s, rule=None): s.rule = rule
    def near(s, el, pick):
        n = pick(el.now); return El(el.app, n.id) if n else None
    def GetParentElement(s, el): return s.near(el, lambda n: n.up)
    def GetFirstChildElement(s, el): return s.near(el, lambda n: next(iter(n.kids), None))
    def GetLastChildElement(s, el): return s.near(el, lambda n: next(iter(n.kids[::-1]), None))
    def beside(s, el, by): return s.near(el, lambda n: (lambda k, i: k[i + by] if 0 <= i + by < len(k) else None)(n.up.kids, n.up.kids.index(n)) if n.up else None)
    def GetNextSiblingElement(s, el): return s.beside(el, 1)
    def GetPreviousSiblingElement(s, el): return s.beside(el, -1)
    def NormalizeElement(s, el): return el


class Automation:
    """Windows' accessibility, with windows to look into."""
    ConnectionTimeout = TransactionTimeout = 0; AutoSetFocus = False
    def __init__(s, desk): s.__dict__["desk"] = desk; s.RawViewCondition = s.ControlViewCondition = s.ContentViewCondition = Rule(lambda e: True); s.RawViewWalker = s.ControlViewWalker = s.ContentViewWalker = Walker()
    def __getattr__(s, name):
        if name.startswith("_") or not name[:1].isupper(): raise AttributeError(name)
        raise windows.needs(f"IUIAutomation.{name}")
    def QueryInterface(s, *a): return s
    def CreateCacheRequest(s): return Ask()
    def CreatePropertyCondition(s, p, value):
        if p not in PROPS: windows.note("needs", f"accessibility property {p}"); return Rule(lambda e: False)
        what, loose = PROPS[p], isinstance(value, str)
        return Rule(lambda e: (lambda x: x == value or loose and str(x) == value)(e.ask(what)))
    def CreatePropertyConditionEx(s, p, value, how=0): what = PROPS.get(p); return Rule(lambda e: str(value).lower() in str(e.ask(what)).lower() if how & 2 else str(e.ask(what)).lower() == str(value).lower())
    def CreateAndCondition(s, a, b): return Rule(lambda e: a.fits(e) and b.fits(e))
    def CreateOrCondition(s, a, b): return Rule(lambda e: a.fits(e) or b.fits(e))
    def CreateNotCondition(s, a): return Rule(lambda e: not a.fits(e))
    def CreateTrueCondition(s): return Rule(lambda e: True)
    def CreateFalseCondition(s): return Rule(lambda e: False)
    def CreateTreeWalker(s, rule): return Walker(rule)
    def CompareElements(s, a, b): return a == b
    def ElementFromHandle(s, hwnd, *_):
        app, part = s.desk.window(hwnd)
        if not app: raise gone()
        return El(app, "window" if app.hwnd == number(hwnd) else "pane")
    def ElementFromHandleBuildCache(s, hwnd, ask): return s.ElementFromHandle(hwnd).BuildUpdatedCache(ask)
    def ElementFromPoint(s, p):
        app = s.desk.top_at(p.x, p.y)
        if not app: raise gone()
        n = app.hit(p.x, p.y); return El(app, n.id if n else "window")
    def ElementFromPointBuildCache(s, p, ask): return s.ElementFromPoint(p).BuildUpdatedCache(ask)
    def GetFocusedElement(s):
        app = s.desk.front
        if not app: raise gone()
        return El(app, app.focus if app.node(app.focus) else "window")
    def GetRootElement(s): raise windows.needs("IUIAutomation.GetRootElement")
    def AddAutomationEventHandler(s, *a): pass
    RemoveAutomationEventHandler = AddFocusChangedEventHandler = RemoveFocusChangedEventHandler = AddPropertyChangedEventHandler = AddStructureChangedEventHandler = RemoveAllEventHandlers = AddAutomationEventHandler


# ---- all of it --------------------------------------------------------------------------------------------
class Desk:
    def __init__(s, home):
        s.home, s.apps, s.front, s.numbers, s.count, s.ids, s.hooks, s.keys, s.mouse, s.clip, s.turn, s.taps, s.last = home, [], None, itertools.count(0x20100, 0x100), 0, {}, {}, [0] * 256, (960, 700), {}, 1, [], int(time.monotonic() * 1000) - 60000
        s.volume, s.mute, s.mic, s.pids, s.makers, s.did, s.opens, s.installed = .5, False, False, {}, {}, [], None, {}

    def log(s, app, *what): s.did.append((round(time.time(), 2), app.exe, *what))

    def exe(s, name):
        """The file of a program that only has to be there."""
        import shutil
        at = place(s.home, name); at.parent.mkdir(parents=True, exist_ok=True); at.exists() or shutil.copy2(os.environ["DEVDAY_IDLE"], at); return at

    def program(s, exe):
        """A real process with this name, so that whoever asks who a window belongs to is told. One for each program."""
        import subprocess
        p = s.pids.get(exe)
        if not p or p.poll() is not None:
            at = s.exe(exe); p = s.pids[exe] = windows.Popen.__mro__[1]([str(at)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return p.pid

    def id_of(s, id): return s.ids.setdefault(id, len(s.ids) + 1)
    def window(s, hwnd):
        h = number(hwnd); return next(((a, h - a.hwnd) for a in s.apps if a.hwnd <= h < a.hwnd + 0x100), (None, 0))

    # ---- the order of the windows
    def open(s, app, behind=False):
        with LOCK:
            s.apps.insert(1 if behind and s.apps else 0, app)
            if not behind: s.front = app
        s.tell(0x8002, app.hwnd); behind or s.tell(3, app.hwnd); return app

    def bring(s, app):
        with LOCK:
            top = next((a for a in s.apps if a.owner is app), app)          # what asks something stands over the window that it belongs to
            app.small = False; s.apps.remove(app); s.apps.insert(0, app); s.front = app
            if top is not app: s.apps.remove(top); s.apps.insert(0, top); s.front = top
        s.tell(3, s.front.hwnd)

    def shut(s, app):
        with LOCK:
            for a in [a for a in s.apps if a.owner is app] + [app]:
                if a in s.apps: s.apps.remove(a)
            if s.front not in s.apps: s.front = next((a for a in s.apps if not a.small), None)
        s.tell(0x8001, app.hwnd); s.front and s.tell(3, s.front.hwnd)

    def minimise(s, app):
        with LOCK:
            app.small = True; s.apps.remove(app); s.apps.append(app)
            if s.front is app: s.front = next((a for a in s.apps if not a.small), None)
        s.tell(0x16, app.hwnd); s.front and s.tell(3, s.front.hwnd)

    def top_at(s, x, y): return next((a for a in s.apps if not a.small and a.shown and a.box[0] <= x < a.box[2] and a.box[1] <= y < a.box[3]), None)

    def tell(s, event, hwnd):
        """Whoever asked Windows to be told. The numbers: 3 another window in front, 0x8001 gone, 0x8002 there, 0x8005 the cursor, 0x800E another value."""
        for hook, (low, high, call, pid) in list(s.hooks.items()):
            app, _ = s.window(hwnd)
            if low <= event <= high and (not pid or not app or app.pid == pid):
                with contextlib.suppress(Exception): call(hook, event, hwnd, 0, 0, threading.get_native_id(), windows.tick() & 0xFFFFFFFF)

    # ---- the clipboard, as bytes by format
    def copy(s, text, files=()):
        with LOCK: s.clip = {13: (text + "\0").encode("utf-16-le")}; s.turn += 1
    def pasted(s): return s.clip.get(13, b"").decode("utf-16-le", "replace").split("\0")[0].replace("\r\n", "\n")

    # ---- keys and mouse of the messages
    def held(s): return {name for name, codes in (("shift", (16, 0xA0, 0xA1)), ("ctrl", (17, 0xA2, 0xA3)), ("alt", (18, 0xA4, 0xA5))) if any(s.keys[k] & 0x80 for k in codes)}

    def message(s, hwnd, m, wp, lp):
        """One message to a window. Gives what it answers."""
        app, part = s.window(hwnd)
        if not app: return None
        if m in (0x100, 0x104):
            held, name = s.held() | ({"alt"} if m == 0x104 else set()), NAMES.get(wp) or (chr(wp).lower() if 0x30 <= wp <= 0x5A else {0xBF: "/", 0xBE: ".", 0xBC: ",", 0xBA: ";", 0xC0: "`"}.get(wp, ""))
            n = app.cursor()
            if name and not (len(name) == 1 and not held - {"shift"} and n and n.writes) and not (name == "space" and n and n.writes): app.key(name, held)
        elif m == 0x102:
            if wp not in (8, 9, 13, 27) and wp >= 32:
                if 0xD800 <= wp < 0xDC00: s.half = wp; return 0
                x = chr(0x10000 + ((s.half - 0xD800) << 10) + (wp - 0xDC00)) if 0xDC00 <= wp < 0xE000 else chr(wp); n = app.cursor()
                if n and n.writes: app.type(x)
        elif m == 0x202:
            x, y = app.box[0] + c.c_short(lp & 0xFFFF).value, app.box[1] + c.c_short(lp >> 16 & 0xFFFF).value; n = app.hit(x, y)
            if n: app.press(n)
        elif m == 0x20A: app.scroll(-c.c_short(wp >> 16 & 0xFFFF).value / 120 * .12)
        elif m == 0x319: app.combo({1: "alt+left", 2: "alt+right", 3: "f5"}.get(lp >> 16 & 0xFFF, "")); app.moved()
        elif m == 0x10: app.close()
        elif m == 0x112:
            what = wp & 0xFFF0
            if what == 0xF060: app.close()
            elif what == 0xF020: s.minimise(app)
            elif what in (0xF120, 0xF030): app.small = False; s.tell(0x17, app.hwnd)
        elif m == 0x84: return 1
        elif m == 0xE: return len(app.say_title())
        return 0


# ---- the functions of Windows ----------------------------------------------------------------------------------
MEMORY = {}


ZONES = """Pacific|(UTC-08:00) Pacific Time (US & Canada)|480 Mountain|(UTC-07:00) Mountain Time (US & Canada)|420 Central|(UTC-06:00) Central Time (US & Canada)|360 Eastern|(UTC-05:00) Eastern Time (US & Canada)|300 Atlantic|(UTC-04:00) Atlantic Time (Canada)|240
E. South America|(UTC-03:00) Brasilia|180 GMT|(UTC+00:00) Dublin, Edinburgh, Lisbon, London|0 W. Europe|(UTC+01:00) Amsterdam, Berlin, Bern, Rome, Stockholm, Vienna|-60 Romance|(UTC+01:00) Brussels, Copenhagen, Madrid, Paris|-60 Central European|(UTC+01:00) Sarajevo, Skopje, Warsaw, Zagreb|-60
GTB|(UTC+02:00) Athens, Bucharest|-120 South Africa|(UTC+02:00) Harare, Pretoria|-120 Turkey|(UTC+03:00) Istanbul|-180 Russian|(UTC+03:00) Moscow, St. Petersburg|-180 Arabian|(UTC+04:00) Abu Dhabi, Muscat|-240 India|(UTC+05:30) Chennai, Kolkata, Mumbai, New Delhi|-330
SE Asia|(UTC+07:00) Bangkok, Hanoi, Jakarta|-420 China|(UTC+08:00) Beijing, Chongqing, Hong Kong, Urumqi|-480 Tokyo|(UTC+09:00) Osaka, Sapporo, Tokyo|-540 Korea|(UTC+09:00) Seoul|-540 AUS Eastern|(UTC+10:00) Canberra, Melbourne, Sydney|-600 New Zealand|(UTC+12:00) Auckland, Wellington|-720"""


def registry(desk):
    """What stands in every Windows' registry, as far as somebody may look for it."""
    import struct, winreg as R
    def put(root, path, **values):
        at = R.ROOTS[root]
        for x in path.split("\\"): at = at.keys.setdefault(x.lower(), R.Node(x))
        at.values.update({("" if k == "it" else k).lower(): ("" if k == "it" else k, v, R.REG_DWORD if isinstance(v, int) else R.REG_BINARY if isinstance(v, bytes) else R.REG_SZ) for k, v in values.items()})
    for name, shown, off in re.findall(r"([^|\n]+?)\|([^|]+)\|(-?\d+)\s*", ZONES): put(R.HKEY_LOCAL_MACHINE, "SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\Time Zones\\" + name + " Standard Time", Display=shown, Std=name + " Standard Time", Dlt=name + " Daylight Time", TZI=struct.pack("<lll16x16x", int(off), 0, -60))
    put(R.HKEY_LOCAL_MACHINE, "SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion", ProductName="Windows 11 Pro", DisplayVersion="24H2", CurrentBuild="26100", CurrentBuildNumber="26100", UBR=2)
    folder = lambda x: str(desk.home / x); put(R.HKEY_CURRENT_USER, "Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\User Shell Folders", **{"{374DE290-123F-4565-9164-39C4925E467B}": folder("Downloads"), "Personal": folder("Documents"), "Desktop": folder("Desktop"), "My Pictures": folder("Pictures"), "My Video": folder("Videos"), "My Music": folder("Music")})
    put(R.HKEY_CURRENT_USER, "Software\\Microsoft\\Windows\\Shell\\Associations\\UrlAssociations\\https\\UserChoice", ProgId="ChromeHTML"); put(R.HKEY_CLASSES_ROOT, "ChromeHTML\\shell\\open\\command", it=f'"{place(desk.home, "chrome.exe")}" --single-argument %1')
    put(R.HKEY_CURRENT_USER, "Control Panel\\International", LocaleName="en-US", iMeasure="1", iTime="0", sShortDate="M/d/yyyy", iFirstDayOfWeek="6")
    for name, who in (("Visual Studio Code", "Microsoft Corporation"), ("Google Chrome", "Google LLC"), ("Spotify", "Spotify AB")): put(R.HKEY_LOCAL_MACHINE, "SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\" + name, DisplayName=name, Publisher=who)


def install(desk):
    """From here on this PC has windows."""
    registry(desk)
    u, k = KNOWN["user32"], KNOWN["kernel32"]; app = lambda h: desk.window(h)[0]
    top = lambda h: (lambda a, part: a if a and not part else None)(*desk.window(h))

    def text(h, buf, size):
        a, part = desk.window(h)
        if not a: return 0
        t = (a.say_title() if not part else "Chrome Legacy Window")[:max(0, number(size) - 1)]; buf.value = t; return len(t)
    def name(h, buf, size):
        a, part = desk.window(h)
        if not a: return 0
        buf.value = a.cls if not part else "Chrome_RenderWidgetHostHWND"; return len(buf.value)
    def pid(h, out=None):
        a = app(h)
        if not a: return 0
        if out is not None and number_or_none(out): thing(out).value = a.pid
        return a.pid + 100000
    def number_or_none(x): return x is not None and not (isinstance(x, int) and not x)
    def rect(h, out):
        a, part = desk.window(h)
        if not a: return 0
        a.tree(); b = a.box if not part else a.node("pane").at if a.node("pane") else a.box; r = thing(out); r.left, r.top, r.right, r.bottom = b if not a.small else (-32000, -32000, -31840, -31972); return 1
    def client(h, out):
        a = app(h)
        if not a: return 0
        r = thing(out); r.left, r.top, r.right, r.bottom = 0, 0, a.box[2] - a.box[0], a.box[3] - a.box[1]; return 1
    def shift(sign):
        def f(h, p):
            a = app(h)
            if a: q = thing(p); q.x += sign * a.box[0]; q.y += sign * a.box[1]
            return int(bool(a))
        return f
    def points(a, b, p, n):
        dx, dy = (app(a).box[:2] if app(a) else (0, 0)); ex, ey = (app(b).box[:2] if app(b) else (0, 0)); q = thing(p)
        if hasattr(q, "left"): q.left += dx - ex; q.right += dx - ex; q.top += dy - ey; q.bottom += dy - ey
        elif hasattr(q, "x"): q.x += dx - ex; q.y += dy - ey
        return 1
    def every(call, more):
        for a in list(desk.apps):
            if not call(a.hwnd, number(more)): break
        return 1
    def children(h, call, more):
        a = top(h)
        if a and a.web: call(a.hwnd + 1, number(more))
        return 1
    def neighbour(h, how):
        a, how = top(h), number(how)
        if not a: return 0
        i = desk.apps.index(a)
        if how == 4: return a.owner.hwnd if a.owner and a.owner in desk.apps else 0
        if how == 5: return a.hwnd + 1 if a.web else 0
        j = {0: 0, 1: len(desk.apps) - 1, 2: i + 1, 3: i - 1}.get(how, -1); return desk.apps[j].hwnd if 0 <= j < len(desk.apps) and (how < 2 or j != i) else 0
    def long(h, n):
        a = app(h); n = number(n); n = n - (1 << 32) if n > 1 << 31 else n
        if not a: return 0
        return {-16: 0x14CF0000 if not a.owner else 0x94C80000, -20: 0x100}.get(n, 0)
    def ancestor(h, how): a = app(h); return a.hwnd if a else 0
    def parent(h): a, part = desk.window(h); return a.hwnd if a and part else a.owner.hwnd if a and a.owner else 0
    def to_front(h, *_):
        a = top(h)
        if a: desk.bring(a)
        return int(bool(a))
    def show(h, how):
        a, how = top(h), number(how)
        if not a: return 0
        if how in (2, 6, 7, 11): desk.minimise(a)
        elif how == 0: a.shown = False
        else:
            a.small, a.shown = False, True
            if how == 3: a.box = (0, 0, WIDTH, HEIGHT - 40); a.moved()
            if how in (1, 3, 5, 9, 10): desk.bring(a)
        return 1
    def place(h, after, x, y, wide, high, flags):
        a, flags = top(h), number(flags)
        if not a: return 0
        x, y, wide, high = (c.c_int(number(v)).value for v in (x, y, wide, high)); l, t, r, b = a.box
        if not flags & 2: r, b, l, t = r - l + x, b - t + y, x, y
        if not flags & 1: r, b = l + wide, t + high
        a.box = (l, t, r, b); a.moved(); return 1
    def moved(h, x, y, wide, high, again=1): return place(h, 0, x, y, wide, high, 4)
    def send(h, m, a, b, flags, ms, out=None):
        if number(m) == 0xD and top(h):
            buf = (c.c_wchar * number(a)).from_address(number(b)); t = top(h).say_title()[:number(a) - 1]; buf.value = t; got = len(t)
        else: got = desk.message(h, number(m), number(a), number(b))
        if got is None: windows.LAST.error = 1400; return 0
        if out is not None: thing(out).value = got
        return 1
    def post(h, m, a, b):
        if not number(h) or number(h) in (0xFFFF,): return 1
        got = desk.message(h, number(m), number(a), number(b)); return int(got is not None)
    def under(p): a = desk.top_at(p.x, p.y); return (a.hwnd + 1 if a.web and (lambda n: n and n.at[1] <= p.y < n.at[3])(a.node("pane")) else a.hwnd) if a else 0
    def inner(h, p, how=0): a, part = desk.window(h); return a.hwnd + 1 if a and a.web and not part and (lambda n: n and n.at[1] <= p.y + a.box[1] < n.at[3])(a.node("pane")) else a.hwnd + part if a else 0
    def state(n): return -32768 if number(n) in down else 0          # his own hands: nobody touches this PC but a program that sends keys as if it had some
    def keyboard(buf): [buf.__setitem__(i, v) for i, v in enumerate(desk.keys)]; return 1
    def set_keyboard(buf): desk.keys[:] = list(buf); return 1
    def cursor(p): thing(p).x, thing(p).y = desk.mouse; return 1
    def screens(a, b, call, d):
        r = w.RECT(0, 0, WIDTH, HEIGHT); call(1, None, c.pointer(r), number(d)); return 1
    def monitor(h, out):
        x = thing(out); x_ = getattr(x, "monitor", None) or getattr(x, "rcMonitor", None)
        for name, high in (("rcMonitor", HEIGHT), ("rcWork", HEIGHT - 40), ("monitor", HEIGHT), ("work", HEIGHT - 40), ("all", HEIGHT), ("free", HEIGHT - 40)):
            r = getattr(x, name, None)
            if hasattr(r, "right"): r.left, r.top, r.right, r.bottom = 0, 0, WIDTH, high
        if not x_:
            rects = [f[0] for f in x._fields_ if f[1] is w.RECT]
            for f, high in zip(rects, (HEIGHT, HEIGHT - 40)): r = getattr(x, f); r.left, r.top, r.right, r.bottom = 0, 0, WIDTH, high
        for f in x._fields_:
            if f[0].lower() in ("dwflags", "flags", "main", "first"): setattr(x, f[0], 1)
        return 1
    def threads(thread, out):
        g = thing(out); a = desk.front if not number(thread) else next((a for a in desk.apps if a.pid + 100000 == number(thread)), None)
        if not a: return 0
        names = [f[0] for f in g._fields_]
        for f in names:
            if f.lower().removeprefix("hwnd") in ("active", "focus"): setattr(g, f, a.hwnd if a is desk.front or f.lower().endswith("active") and False else 0)
        return 1
    def metric(n): return {0: WIDTH, 1: HEIGHT, 76: 0, 77: 0, 78: WIDTH, 79: HEIGHT, 80: 1, 0x1000: 0, 16: WIDTH, 17: HEIGHT - 40, 43: 3, 19: 1, 67: 0, 49: 16, 50: 16, 11: 32, 12: 32, 4: 23}.get(number(n), 0)
    def attribute(h, what, out, size):
        a, what = app(h), number(what)
        if not a: return -2147024890
        x = thing(out)
        if what == 9: x.left, x.top, x.right, x.bottom = a.box
        else: x.value = 0
        return 0
    def hook(low, high, module, call, pid_, thread, flags): n = hold("hook"); desk.hooks[n] = number(low), number(high), call, number(pid_); return n
    def unhook(h): return int(bool(desk.hooks.pop(number(h), None)))

    # pictures: a sheet of memory that a window or the screen is painted on
    def sheet_of(dc): x = windows.HANDLES.get(number(dc)); return x.get("sheet") if isinstance(x, dict) else None
    def new_sheet(dc, head, use, out, section=None, offset=0):
        import struct
        wide, high = struct.unpack_from("<ii", bytes(head), 4); high = abs(high); b = c.create_string_buffer(max(4, wide * high * 4)); thing(out).value = c.addressof(b); return hold(dict(wide=wide, high=high, room=b))
    def select(dc, x):
        d, x = windows.HANDLES.get(number(dc)), windows.HANDLES.get(number(x)); was = d.get("id") or 1
        if isinstance(x, dict) and "room" in x: d["sheet"], d["id"] = x, next(n for n, v in windows.HANDLES.items() if v is x)
        return was
    def paint(sheet, image, x=0, y=0):
        from PIL import Image
        whole = Image.new("RGBA", (sheet["wide"], sheet["high"]), (0, 0, 0, 0)); whole.paste(image.convert("RGB"), (x, y)); raw = whole.tobytes("raw", "BGRA"); c.memmove(sheet["room"], raw, len(raw)); return 1
    def print_window(h, dc, how):
        a, sheet = app(h), sheet_of(dc)
        return paint(sheet, a.photo()) if a and sheet and not a.small else 0
    def blit(dc, x, y, wide, high, src, sx, sy, rop):
        from PIL import Image
        sheet = sheet_of(dc); all_ = Image.new("RGB", (WIDTH, HEIGHT), (32, 64, 96)); [all_.paste(a.photo(), a.box[:2]) for a in desk.apps[::-1] if a.shown and not a.small]
        return paint(sheet, all_.crop((number(sx), number(sy), number(sx) + number(wide), number(sy) + number(high))), number(x), number(y)) if sheet else 0
    def drop(h): windows.HANDLES.pop(number(h), None); return 1

    # keys and the mouse as from a hand: whoever listens to them hears each one first and can hold it back, then it goes to the window that is in front or under the pointer
    listens, down, was = {}, set(), dict(at=(0, 0), up=(0, 0, 0.0), half=0)
    def listen(kind, call, module, thread): n = hold("told of keys"); listens[n] = number(kind), call; return n
    def no_more(h): return int(bool(listens.pop(number(h), None)) or bool(HANDLES_.pop(number(h), None)))
    HANDLES_ = windows.HANDLES
    def heard(kind, message, raw):
        b = c.create_string_buffer(raw, len(raw)); return any([call(0, message, c.addressof(b)) for k, call in list(listens.values()) if k == kind])
    def input_(n, data, size):
        import struct
        at, n = c.addressof(thing(data)), number(n)
        for i in range(n):
            raw = c.string_at(at + i * number(size), number(size)); kind = struct.unpack_from("<I", raw)[0]
            if kind == 0:
                x, y, more, flags, _, extra = struct.unpack_from("<iiIII4xQ", raw, 8)
                if flags & 0x8000: desk.mouse = (x * WIDTH >> 16, y * HEIGHT >> 16)
                elif flags & 1: desk.mouse = (desk.mouse[0] + x, desk.mouse[1] + y)
                x, y = desk.mouse; message = next((m for f, m in ((2, 0x201), (4, 0x202), (8, 0x204), (16, 0x205), (32, 0x207), (64, 0x208), (0x800, 0x20A)) if flags & f), 0x200)
                if heard(14, message, struct.pack("<iiIII4xQ", x, y, (more & 0xFFFF) << 16 if message == 0x20A else 0, 1, tick_(), extra)): continue
                a = desk.top_at(x, y)
                if message in (0x201, 0x204): was["at"] = x, y; down.add(1 if message == 0x201 else 2)
                if message in (0x202, 0x205): down.discard(1 if message == 0x202 else 2)
                if not a or a.small: continue
                if message in (0x202, 0x205):
                    fx, fy = was["at"]; now = time.monotonic(); twice = message == 0x202 and was["up"][:2] == (x, y) and now - was["up"][2] < .5; was["up"] = x, y, now; desk.bring(a)
                    if abs(fx - x) + abs(fy - y) > 6: a.dropped(dict(from_x=fx - a.box[0], from_y=fy - a.box[1], to_x=x - a.box[0], to_y=y - a.box[1]), None); continue
                    how = "right" if message == 0x205 else "double" if twice else "left"; hit = a.hit(x, y)
                    if hasattr(a, "pointed"): a.pointed(hit, how, dict(x=x - a.box[0], y=y - a.box[1]))
                    elif hit: a.press(hit, how)
                elif message == 0x20A: a.scroll(-c.c_short(more & 0xFFFF).value / 120 * .12)
            elif kind == 1:
                vk, scan, flags, _, extra = struct.unpack_from("<HHII4xQ", raw, 8); up = bool(flags & 2); letter = bool(flags & 4)
                if heard(13, 0x101 if up else 0x100, struct.pack("<IIIIQ", 0xE7 if letter else vk, scan, 0x10 | 0x80 * up, tick_(), extra)): continue
                if letter:
                    if up: continue
                    if 0xD800 <= scan < 0xDC00: was["half"] = scan; continue
                    x = chr(0x10000 + ((was["half"] - 0xD800) << 10) + scan - 0xDC00) if 0xDC00 <= scan < 0xE000 else chr(scan)
                    if desk.front: desk.front.type(x)
                    continue
                if up: down.discard(vk); continue
                down.add(vk); held_ = {m for m, codes in (("shift", (16, 0xA0, 0xA1)), ("ctrl", (17, 0xA2, 0xA3)), ("alt", (18, 0xA4, 0xA5)), ("win", (91, 92))) if down & set(codes)}
                if vk in (16, 17, 18, 91, 92) or 0xA0 <= vk <= 0xA5 or not desk.front: continue
                name = NAMES.get(vk) or (chr(vk).lower() if 0x30 <= vk <= 0x5A else {0xBF: "/", 0xBE: ".", 0xBC: ",", 0xBA: ";", 0xC0: "`"}.get(vk, "")); a = desk.front; n_ = a.cursor()
                if len(name) == 1 and not held_ - {"shift"} and (n_ and n_.writes): a.type(name.upper() if "shift" in held_ else name)
                elif name == "space" and n_ and n_.writes and not held_: a.type(" ")
                elif name: a.key(name, held_)
        return n
    def rect_all(out): r = thing(out); r.left, r.top, r.right, r.bottom = 0, 0, WIDTH, HEIGHT; return 1
    def tick_(): return int(time.monotonic() * 1000) & 0xFFFFFFFF

    # the clipboard and its memory
    def alloc(flags, size): b = c.create_string_buffer(max(1, number(size))); MEMORY[c.addressof(b)] = b; return c.addressof(b)
    def size(h): b = MEMORY.get(number(h)); return len(b) if b is not None else 0
    def empty(): desk.clip.clear(); desk.turn += 1; return 1
    def set_clip(kind, h):
        b = MEMORY.get(number(h)); desk.clip[number(kind)] = b.raw if b is not None else b""; desk.turn += 1; return number(h) or 1
    def get_clip(kind):
        data = desk.clip.get(number(kind)); return windows.fails(0, 0)() if data is None else (lambda at: (c.memmove(at, data, len(data)), at)[1])(alloc(0, len(data)))
    def next_format(n): kinds = [*desk.clip]; n = number(n); i = kinds.index(n) + 1 if n in kinds else 0; return kinds[i] if i < len(kinds) else 0

    def go(owner, verb, file, rest, home, how): return 42 if desk.opens(str(getattr(file, "value", file) or ""), str(getattr(rest, "value", rest) or "")) is not False else 2

    u.update(GetWindowTextW=text, GetWindowTextLengthW=lambda h: len(app(h).say_title()) if app(h) else 0, GetClassNameW=name, GetWindowThreadProcessId=pid, GetWindowRect=rect, GetClientRect=client, ScreenToClient=shift(-1), ClientToScreen=shift(1), MapWindowPoints=points,
             EnumWindows=every, EnumChildWindows=children, EnumThreadWindows=lambda t, call, more: 1, GetWindow=neighbour, GetTopWindow=lambda h: desk.apps[0].hwnd if desk.apps else 0, GetWindowLongW=long, GetWindowLongPtrW=long, GetClassLongPtrW=lambda *a: 0, GetAncestor=ancestor, GetParent=parent,
             GetForegroundWindow=lambda: desk.front.hwnd if desk.front else 0, SetForegroundWindow=to_front, BringWindowToTop=to_front, SwitchToThisWindow=to_front, AllowSetForegroundWindow=lambda p: 1, ShowWindow=show, ShowWindowAsync=show, SetWindowPos=place, MoveWindow=moved,
             IsWindow=lambda h: int(bool(app(h))), IsWindowVisible=lambda h: int(bool(app(h) and app(h).shown)), IsIconic=lambda h: int(bool(app(h) and app(h).small)), IsZoomed=lambda h: int(bool(app(h) and app(h).box == (0, 0, WIDTH, HEIGHT - 40))), IsWindowEnabled=lambda h: int(bool(app(h) and not any(a.owner is app(h) for a in desk.apps))),
             IsHungAppWindow=lambda h: 0, IsWindowUnicode=lambda h: 1, IsChild=lambda a, b: int(bool(app(b) and app(a) is app(b) and number(a) != number(b))), GetLastActivePopup=lambda h: next((a.hwnd for a in desk.apps if a.owner is app(h)), number(h)) if app(h) else 0, GetDesktopWindow=lambda: 0x10010, GetShellWindow=lambda: 0,
             SendMessageTimeoutW=send, SendMessageW=lambda h, m, a, b: desk.message(h, number(m), number(a), number(b)) or 0, PostMessageW=post, SendNotifyMessageW=post, WindowFromPoint=under, ChildWindowFromPointEx=inner, RealChildWindowFromPoint=inner,
             GetAsyncKeyState=state, GetKeyState=state, GetKeyboardState=keyboard, SetKeyboardState=set_keyboard, AttachThreadInput=lambda *a: 1, GetKeyboardLayout=lambda *a: 0x04090409, VkKeyScanExW=lambda x, *a: windows.key_of(x), GetCursorPos=cursor, GetPhysicalCursorPos=cursor,
             EnumDisplayMonitors=screens, MonitorFromWindow=lambda *a: 1, MonitorFromPoint=lambda *a: 1, MonitorFromRect=lambda *a: 1, GetMonitorInfoW=monitor, GetDpiForWindow=lambda h: 96 if app(h) else 0, GetDpiForSystem=lambda: 96, GetWindowDpiAwarenessContext=lambda h: 1, GetAwarenessFromDpiAwarenessContext=lambda x: 2,
             GetGUIThreadInfo=threads, GetSystemMetrics=metric, GetSystemMetricsForDpi=lambda n, d: metric(n), SetWinEventHook=hook, UnhookWinEvent=unhook, NotifyWinEvent=lambda *a: 0, GetMenu=lambda h: 0, GetPropW=lambda *a: 0, GetWindowDisplayAffinity=lambda h, out: setattr(thing(out), "value", 0) or 1, SetWindowDisplayAffinity=lambda *a: 1,
             OpenClipboard=lambda h: 1, CloseClipboard=lambda: 1, EmptyClipboard=empty, SetClipboardData=set_clip, GetClipboardData=get_clip, GetClipboardSequenceNumber=lambda: desk.turn, GetClipboardOwner=lambda: 0, IsClipboardFormatAvailable=lambda n: int(number(n) in desk.clip), EnumClipboardFormats=next_format, CountClipboardFormats=lambda: len(desk.clip),
             GetClipboardFormatNameW=lambda *a: 0, AddClipboardFormatListener=lambda h: 1, RemoveClipboardFormatListener=lambda h: 1, GetOpenClipboardWindow=lambda: 0, CreateWindowExW=lambda *a: 0x90010, DestroyWindow=lambda h: 1, RegisterClassW=lambda *a: 1, RegisterClassExW=lambda *a: 1, UnregisterClassW=lambda *a: 1,
             DefWindowProcW=lambda *a: 0, SetLayeredWindowAttributes=lambda *a: 1, RegisterHotKey=lambda *a: 1, UnregisterHotKey=lambda *a: 1, GetDoubleClickTime=lambda: 500, GetSysColor=lambda n: 0xFFFFFF, SystemParametersInfoW=lambda *a: 0, HungWindowFromGhostWindow=lambda h: 0, GhostWindowFromHungWindow=lambda h: 0, GetMenuItemCount=lambda h: -1,
             GetWindowPlacement=lambda h, out: 1 if app(h) else 0, GetDlgCtrlID=lambda h: 0, GetDC=lambda h: 0, GetWindowDC=lambda h: hold("the picture of a window") if app(h) else 0, PrintWindow=print_window, ReleaseDC=lambda *a: 1, GetIconInfo=lambda *a: 0, SetWindowsHookExW=listen, CallNextHookEx=lambda *a: 0, UnhookWindowsHookEx=no_more, SendInput=input_, SetThreadDpiAwarenessContext=lambda x: 2, GetClipCursor=lambda out: rect_all(out), SetCursorPos=lambda x, y: setattr(desk, "mouse", (number(x), number(y))) or 1, MapVirtualKeyExW=lambda k_, how, more: windows.place_of(k_, 0) or number(k_) & 0xFF or 1, GetCaretBlinkTime=lambda: 530, FlashWindowEx=lambda *a: 0, CloseWindow=lambda h: 1, LockWorkStation=lambda: 1)
    k.update(GlobalAlloc=alloc, GlobalLock=lambda h: number(h), GlobalUnlock=lambda h: 1, GlobalSize=size, GlobalFree=lambda h: MEMORY.pop(number(h), None) and 0, GetACP=lambda: 1252, GetConsoleCP=lambda: 65001, CreateMutexW=lambda *a: hold("a lock"), ReleaseMutex=lambda h: 1, SetPriorityClass=lambda *a: 1, GetCurrentProcess=lambda: 0xFFFFFFFF, GetThreadPriority=lambda h: 0,
             ProcessIdToSessionId=lambda p, out: setattr(thing(out), "value", 1) or 1, GetUserDefaultLocaleName=lambda buf, n: (setattr(buf, "value", "en-US"), 6)[1], GetLogicalDrives=lambda: 4, SetThreadExecutionState=lambda n: 1, Beep=lambda *a: 1, GetModuleHandleW=lambda n: 0x400000, GetUserDefaultGeoName=lambda buf, n: (setattr(buf, "value", "US"), 3)[1])
    windows.SYSTEM.add("gdi32"); KNOWN.setdefault("gdi32", {}).update(CreateCompatibleDC=lambda dc: hold(dict(sheet=None)), CreateDIBSection=new_sheet, SelectObject=select, BitBlt=blit, GdiFlush=lambda: 1, DeleteObject=drop, DeleteDC=drop)
    KNOWN.setdefault("advapi32", {}).update(OpenSCManagerW=lambda *a: 0, OpenServiceW=lambda *a: 0, QueryServiceStatus=lambda *a: 0, CloseServiceHandle=lambda h: 1)          # no service answers: the search index of Windows is off here, and a program has to look for files itself
    def programs(kind, room, size, need):
        """The programs that run, as Windows lists them: 256 bytes each, and the names behind, in letters as wide as they are here."""
        import struct
        if number(kind) != 5: return 0xC0000003
        rows = [("System", 4), *((os.path.basename(x), p) for p, x in {a.pid: a.exe for a in desk.apps}.items()), ("python.exe", os.getpid())]; long = [(256 + 4 * len(n) + 4 + 7) & ~7 for n, _ in rows]; at = c.addressof(room); total = sum(long)
        if need is not None: thing(need).value = total
        if number(size) < total: return 0xC0000004
        for i, ((name, pid_), n) in enumerate(zip(rows, long)):
            raw = name.encode("utf-32le"); b = bytearray(n); struct.pack_into("<II", b, 0, n if i < len(rows) - 1 else 0, 1); struct.pack_into("<HH4xQ", b, 56, 2 * len(name), 2 * len(name) + 2, at + 256); struct.pack_into("<i4xQQII", b, 72, 8, pid_, 4, 1, 1); b[256:256 + len(raw)] = raw; c.memmove(at, bytes(b), n); at += n
        return 0
    KNOWN.setdefault("ntdll", {})["NtQuerySystemInformation"] = programs
    import win32job
    for name, does in dict(CreateJobObject=lambda *a: hold("some programs that end together"), QueryInformationJobObject=lambda *a: dict(BasicLimitInformation=dict(LimitFlags=0)), SetInformationJobObject=lambda *a: None, AssignProcessToJobObject=lambda *a: None, TerminateJobObject=lambda *a: None, JobObjectExtendedLimitInformation=9, JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE=0x2000).items(): setattr(win32job, name, does)
    KNOWN.setdefault("shlwapi", {})["AssocIsDangerous"] = lambda end: int(str(getattr(end, "value", end)).lower() in {".exe", ".bat", ".cmd", ".com", ".scr", ".msi", ".ps1", ".vbs", ".js", ".jse", ".wsf", ".hta", ".reg", ".lnk", ".url", ".chm", ".cpl", ".pif"})
    KNOWN["dwmapi"]["DwmGetWindowAttribute"] = attribute; KNOWN["dwmapi"]["DwmSetWindowAttribute"] = lambda *a: 0; KNOWN["dwmapi"]["DwmFlush"] = lambda: 0
    KNOWN["shcore"]["GetDpiForMonitor"] = lambda m, kind, x, y: (setattr(thing(x), "value", 96), setattr(thing(y), "value", 96), 0)[2]
    KNOWN["shell32"].update(ShellExecuteW=go, SHGetStockIconInfo=lambda *a: 1, SHQueryUserNotificationState=lambda out: setattr(thing(out), "value", 5) or 0)
    def session(server, id, what, out, size):
        """An unlocked session of somebody who is signed in: level 1, session 1, active, and 1 for unlocked."""
        b = c.create_string_buffer(256); c.cast(b, c.POINTER(c.c_uint32))[0] = 1; q = c.cast(c.addressof(b) + 8, c.POINTER(c.c_uint32)); q[0], q[1], q[2] = 1, 0, 1
        if number(what) != 25: return None
        MEMORY[c.addressof(b)] = b; thing(out).value = c.addressof(b); thing(size).value = 256; return 1
    KNOWN.setdefault("wtsapi32", {}).update(WTSRegisterSessionNotification=lambda *a: 1, WTSQuerySessionInformationW=session, WTSFreeMemory=lambda p: 0)
    KNOWN["oleacc"] = dict(AccessibleObjectFromWindow=lambda *a: -2147467259)          # the older way to ask a page is not here: pages answer the new one
    windows.SYSTEM.add("mmdevapi"); KNOWN["mmdevapi"] = dict(ActivateAudioInterfaceAsync=lambda *a: -2147023728)          # nobody can listen to what plays here
    import collections, sys
    sys.getwindowsversion = lambda: collections.namedtuple("sys_getwindowsversion", "major minor build platform service_pack platform_version product_type")(10, 0, 26100, 2, "", (10, 0, 26100), 1)

    import comtypes.client
    machine = Automation(desk); was = comtypes.client.CreateObject
    comtypes.client.CreateObject = lambda progid, *a, **more: machine if str(progid).lower() == "{e22ad333-b25f-460c-83d0-0581107395c9}" else was(progid, *a, **more)
    os.startfile = lambda file, *a: desk.opens(str(file), " ".join(map(str, a[1:2])))
    return desk


# ---- the driver ----------------------------------------------------------------------------------------------------
class Driver:
    """What Cua Driver would answer: which windows there are, what is in one, and the hands. A small program at its place passes the lines on, so TerpPilot's own side of it is the real one."""
    def __init__(s, desk, socket_at):
        s.desk, s.snaps, s.n = desk, {}, 0
        s.sock = socket.socket(socket.AF_UNIX); s.sock.bind(str(socket_at)); s.sock.listen(8); threading.Thread(target=s.serve, daemon=True).start()

    def serve(s):
        while True: threading.Thread(target=s.one, args=(s.sock.accept()[0],), daemon=True).start()

    def one(s, conn):
        with conn, conn.makefile("rwb") as f:
            for line in f:
                m = json.loads(line)
                if "id" not in m: continue
                if m["method"] == "initialize": r = dict(protocolVersion="2025-06-18", serverInfo=dict(name="cua-driver", version="0.85.0"), capabilities={})
                elif m["method"] == "tools/call":
                    try: text, data, image = s.call(m["params"]["name"], m["params"].get("arguments") or {}); r = dict(content=[dict(type="text", text=text)] + ([dict(type="image", data=image, mimeType="image/png")] if image else []), structuredContent=data)
                    except Exception as e: r = dict(isError=True, content=[dict(type="text", text=str(e) or repr(e))])
                else: r = {}
                f.write(json.dumps(dict(jsonrpc="2.0", id=m["id"], result=r)).encode() + b"\n"); f.flush()

    def window(s, a):
        app, _ = s.desk.window(a.get("window_id") or 0)
        if not app: raise ValueError(f"window {a.get('window_id')} not found")
        return app

    def part(s, app, a):
        if token := a.get("element_token"):
            snap, _, i = str(token).rpartition(":"); id = s.snaps.get(snap, {}).get(int(i)); n = id and app.node(id)
            if not n: raise ValueError(f"stale element token {token}: take a new snapshot")
            return n
        if "x" in a: return app.hit(app.box[0] + a["x"], app.box[1] + a["y"])

    def call(s, name, a):
        d = s.desk
        if name == "list_windows":
            return "", dict(windows=[dict(window_id=x.hwnd, pid=x.pid, app_name=x.exe, title=x.say_title(), is_on_screen=x.shown and not x.small, minimized=x.small, z_index=len(d.apps) - i, bounds=dict(x=x.box[0], y=x.box[1], width=x.box[2] - x.box[0], height=x.box[3] - x.box[1])) for i, x in enumerate(d.apps) if x.shown]), None
        if name == "list_apps": return "", dict(apps=[dict(name=n, launch_path=p, bundle_id=p, running=False) for n, p in d.installed.items()]), None
        if name in ("set_agent_cursor_enabled", "set_agent_cursor"): return "", {}, None
        app = s.window(a)
        if name == "get_window_state":
            data = {}
            if a.get("include_accessibility_tree", True): data = s.snapshot(app, a)
            image = None
            if a.get("include_screenshot", True) and not a.get("query"):
                p = app.photo(); most = a.get("max_image_dimension") or 0
                if most and max(p.size) > most: k = most / max(p.size); p = p.resize((round(p.width * k), round(p.height * k)))
                out = io.BytesIO(); p.save(out, "PNG"); image = base64.b64encode(out.getvalue()).decode()
            return "", dict(data, window_title=app.say_title(), app_name=app.exe), image
        if name == "bring_to_front": d.bring(app); return "", {}, None
        if any(x.owner is app for x in d.apps): raise ValueError("the window is waiting for a dialog")
        if name in ("click", "right_click", "double_click"):
            n = s.part(app, a)
            if not n: raise ValueError("nothing there")
            kind = "right" if name == "right_click" or a.get("button") == "right" else "double" if name == "double_click" or a.get("count") == 2 else "left"
            app.pointed(n, kind, a) if hasattr(app, "pointed") else app.press(n, kind); return "", {}, None
        if name == "set_value":
            n = s.part(app, a)
            if not n or not n.put: raise ValueError("this element does not take a value")
            app.write(n, str(a["value"])); return "", {}, None
        if name == "type_text": app.type(str(a["text"])); return "", {}, None
        if name in ("press_key", "hotkey"):
            keys = [str(x).lower() for x in (a.get("keys") or [*(a.get("modifiers") or []), a["key"]])]; alias = {"control": "ctrl", "return": "enter", "esc": "escape", "page_up": "pageup", "page_down": "pagedown", "super": "win", "cmd": "win"}
            keys = [alias.get(x, x) for x in keys]; app.key(keys[-1], set(keys[:-1])); return "", {}, None
        if name == "scroll": app.scroll({"up": -1, "down": 1}.get(a.get("direction"), 0) * (.9 if a.get("by") == "page" else .1) * float(a.get("amount") or 1)); return "", {}, None
        if name == "invoke_menu":
            if app.menu([str(x) for x in a["path"]]) is False: raise ValueError(f"no menu item {a['path']}")
            app.moved(); return "", {}, None
        if name == "drag" and app.dropped(a, None) is not False: return "", {}, None
        windows.note("needs", f"the driver's {name}"); raise ValueError(f"unknown tool {name}: tool not found")

    def snapshot(s, app, a):
        s.n += 1; snap, rows, lines, ids, words = f"s{s.n}", [], [], {}, str(a.get("query") or "").casefold()
        focus = app.focus

        def go(n, deep, up):
            i = None
            if n.role != "Text":
                i = len(ids) + 1; ids[i] = n.id; l, t, r, b = n.at
                e = dict(element_index=i, role=n.role, label=n.name, value=n.value, frame=dict(x=l, y=t, w=r - l, h=b - t), enabled=not n.get("off"), focused=n.id == focus, actions=[*(["invoke"] if n.do else []), *(["set_value"] if n.put else []), *(["toggle"] if "ticked" in n.more else [])])
                if up: e["parent_index"] = up
                if "chosen" in n.more or "ticked" in n.more: e["selected"] = bool(n.get("chosen", n.get("ticked")))
                if "open" in n.more: e["open"] = bool(n.get("open"))
                if n.get("secret"): e["is_password"] = True; e["value"] = ""
                if n.get("options"): e["options"] = list(n.get("options"))
                if not words or words in f"{n.name} {n.value}".casefold(): rows.append(e)
            quoted = n.name.replace("\n", " ").replace('"', "'"); lines.append("  " * deep + (f'- Text "{quoted}"' if n.role == "Text" else f'- [{i}] {n.role} "{quoted}"'))
            for x in n.kids: go(x, deep + 1, i or up)
        with LOCK: go(app.tree(), 0, None)
        s.snaps[snap] = ids
        while len(s.snaps) > 40: s.snaps.pop(next(iter(s.snaps)))
        return dict(snapshot_id=snap, elements=rows[:int(a.get("max_elements") or 5000)], tree_markdown="\n".join(lines), elements_complete=True)


PASSES = '''#!%s
import socket, sys, threading, os
s = socket.socket(socket.AF_UNIX); s.connect(%r); f = s.makefile("rwb", 0)
def back():
    for line in f: sys.stdout.buffer.write(line); sys.stdout.buffer.flush()
    os._exit(0)
threading.Thread(target=back, daemon=True).start()
for line in sys.stdin.buffer: f.write(line)
'''
