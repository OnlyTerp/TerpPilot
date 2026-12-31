"""Programs that take a key or a press in the background without a word, and do nothing with it.

Two ways reach them, and which one is chosen before the first press, from the kind of window it is:
- told: the message goes to the window as everywhere else, but it is told first that it has the keyboard, and afterwards that it is gone again. Most of them only wait for that.
  Nothing moves, and the real keyboard stays where he types;
- front: the window comes to the front for a moment, gets a real key or a real press, and what he had in front comes back (pilot.py does that, never while he types).
  Programs that ask Windows themselves which keys are down hear nothing else.
A key that may have worked is never sent a second time from here. Whether anything came of it is looked up in the window, and data/deaf.json keeps which way was seen to work for
that program and which one was not, so that the next request goes the right way at once.
"""
import contextlib
import ctypes as c
import json
import mmap
import re
import time
from pathlib import Path

import chords
import gaming
import knobs
import letgo
import letup
import native
import privacy
import physical
import terminal
import tk
import writing
from gaming import owner
from native import u, w
from pc import Trouble, keep

TOOLS = re.compile(r"Qt\d*\w*?QWindow\w*|SDL_app|GLFW\d*|HwndWrapper\[.*|WindowsForms\d*\.Window\..*", re.S)       # made with Qt, SDL, GLFW, WPF or WinForms: all five hear everything once they were told
OTHERS = re.compile(r"#\d+|gdk.*|SAL.*|Chrome_.*|Mozilla.*|ConsoleWindowClass|CASCADIA.*|SunAwt.*|Tk.*|CabinetWClass|ExploreWClass|ApplicationFrameWindow|Windows\.UI\..*|WinUI.*|.*Afx.*|Window Class", re.S)        # these hear it, or have a way of their own. The last is winit's, what most programs written in Rust use: it asks for raw input, too, but only for games
ITSELF = (b"GetRawInputData", b"GetRawInputBuffer", b"DirectInput8Create")               # what the file of a program names that reads the keyboard itself
FAR = {33, 34, 35, 36, 37, 38, 39, 40, 45, 46}            # the arrows and their neighbours say so in the message
WAYS = ("told", "front")
for f, args, back in ((u.GetKeyboardLayout, [w.DWORD], c.c_void_p), (u.VkKeyScanExW, [w.WCHAR, c.c_void_p], c.c_short)):
    f.argtypes, f.restype = args, back
path = None                     # the session puts his file here
files = {}                      # what was found in a program's file, by its path


def imports(all_):
    """The names a program's file asks Windows for, from the list that Windows itself reads. In a file of 170 MB that list stands near the end: Blender's and Godot's were not found by looking at the beginning."""
    at = lambda n, size=4: int.from_bytes(all_[n:n + size], "little")
    head = at(0x3C)
    if all_[:2] != b"MZ" or all_[head:head + 4] != b"PE\0\0":
        return set()
    wide = at(head + 24, 2) == 0x20B
    parts = [(at(p + 12), max(at(p + 8), at(p + 16)), at(p + 20)) for p in range(head + 24 + at(head + 20, 2), head + 24 + at(head + 20, 2) + 40 * at(head + 6, 2), 40)]

    def place(rva):
        return next((rva - start + raw for start, size, raw in parts if start <= rva < start + size), None)
    line, names = place(at(head + 24 + (112 if wide else 96) + 8)), set()
    while line and at(line + 12) and len(names) < 50000:
        one, step = place(at(line) or at(line + 16)), 8 if wide else 4
        while one and (it := at(one, step)):
            if not it >> (8 * step - 1) and (word := place(it)):
                names.add(all_[word + 2:max(word + 2, all_.find(b"\0", word + 2, word + 300))])
            one += step
        line += 20
    return names


def itself(hwnd):
    """Does this program read the keyboard and the mouse itself? Its own file names what it asks Windows for."""
    file = privacy.file(owner(hwnd))
    if file and file not in files:
        files[file] = False
        try:
            with open(file, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as all_:
                listed = imports(all_)
                has = lambda name: name in listed or all_.find(name, 0, 64 << 20) >= 0          # by the list, and for one that looks it up while it runs by the word. A game of 200 MB is not read as a whole
                files[file] = any(map(has, ITSELF)) or has(b"GetAsyncKeyState") and not has(b"GetKeyState")      # with both, the first is only for ctrl and the like
        except (OSError, ValueError):
            pass
    return files.get(file, False)


def suspect(hwnd):
    """Is it one of the kinds that can be deaf? A window with ordinary controls in it is not, and one that is gone is no kind at all."""
    kind = native.kind(hwnd)
    return bool(kind) and bool(TOOLS.fullmatch(kind) or not OTHERS.fullmatch(kind) and not terminal.WINDOW.match(kind) and not knobs.children(hwnd))


# ---- what worked before ----------------------------------------------------------
def name(hwnd):
    """The program and the kind of its window, without what changes from start to start."""
    return Path(privacy.file(owner(hwnd)) or "?").name.casefold() + "|" + re.sub(r"\[.*|\d+", "", native.kind(hwnd), flags=re.S)


def kept():
    try:
        all_ = json.loads(path.read_text("utf-8")) if path else {}
        return all_ if isinstance(all_, dict) else {}
    except (OSError, ValueError):
        return {}


def points(hwnd, what):
    mine = kept().get(name(hwnd))
    mine = mine.get(what) if isinstance(mine, dict) else None
    return {x: n for x, n in mine.items() if x in WAYS and isinstance(n, int)} if isinstance(mine, dict) else {}


def way(hwnd, what):
    """How to reach this window: "told", "front", or nothing when it is like any other. what: "keys", "shortcut" or "mouse"."""
    kind, what, short = native.kind(hwnd), "keys" if what == "shortcut" else what, what == "shortcut"
    if TOOLS.fullmatch(kind):
        if kind.startswith("WindowsForms") and short or kind.startswith(("WindowsForms", "HwndWrapper")) and what == "mouse":
            return None                         # WinForms hears shortcuts anyway, and buttons in both are pressed by their name
        if not short and what == "keys" and not kind.startswith(("WindowsForms", "HwndWrapper")):
            return None                         # Qt, SDL and GLFW take single keys and letters as they are; only what is held gets lost
        return "front" if short and chords.SHY.search(kind) and not chords.focus(hwnd) else "told"
    if not suspect(hwnd):
        return None
    if itself(hwnd):                            # also when something moved in the picture once just after it was told: that proves little here
        return "front"
    has = points(hwnd, what)
    return max(WAYS, key=lambda x: has.get(x, 0))              # the one that disturbs him less, when nothing speaks for the other


def pressed(hwnd):
    """Does a text get there as real keys, see text() below? Then a space in it presses the button that has the cursor."""
    return bool(way(hwnd, "keys")) and not TOOLS.fullmatch(native.kind(hwnd))


def learn(hwnd, what, how, saw):
    """Seen to work counts more than seen to do nothing: a key can have nothing to do."""
    if TOOLS.fullmatch(native.kind(hwnd)):          # known, and a shortcut there often shows nothing
        return
    write(hwnd, lambda mine: mine.update({what: dict(points(hwnd, what), **{how: min(6, points(hwnd, what).get(how, 0) + (3 if saw else -1))})}))


def first(hwnd):
    """True once per program: then he is told why a window came up."""
    mine = kept().get(name(hwnd))
    if isinstance(mine, dict) and mine.get("told him"):
        return False
    write(hwnd, lambda mine: mine.update({"told him": True}))
    return True


def write(hwnd, change):
    if not path:
        return
    all_ = kept()
    mine = all_.pop(name(hwnd), None)
    change(mine := mine if isinstance(mine, dict) else {})
    try:
        keep(path, json.dumps(dict(list(all_.items())[-199:], **{name(hwnd): mine}), indent=1, ensure_ascii=False))
    except Trouble:                             # then it is found out again the next time
        pass


def preferred(hwnd, control):
    mine = kept().get(name(hwnd)) if path else None
    return mine.get(control) if isinstance(mine, dict) else None


def remember(hwnd, control, route):
    """Only route and control kind, never words read from the window."""
    if path and not name(hwnd).startswith("?|") and preferred(hwnd, control) != route:
        write(hwnd, lambda mine: mine.update({control: route}))


def ladder(hwnd, control, check, behind, menu, front):
    """For repeat-safe actions only. None means that route did not dispatch.
    A partial delivery, a moving picture or a lost target can never authorize another press."""
    start = preferred(hwnd, control)
    routes = (("behind", behind), ("menu", menu), ("front", front))
    if start == "front":
        routes = routes[2:]
    elif start == "menu" and menu:
        routes = routes[1:]
    last = gone = None          # gone: it went out this way, and nothing was seen of it
    for route, send_one in routes:
        if not send_one:
            continue
        check()
        watch = Watch(hwnd)
        if watch.before is None or watch.moves is None:
            if last is None and route != "front":
                return send_one()
            return dict(ok=False, text="I lost the picture, so I stopped.", back=None, ms=0)
        check()
        result = send_one()
        if result is None:
            continue
        last = result
        if not result["ok"]:
            if unsent(result):
                continue
            return gone or result               # this way was not open, but the one before it was, so "nothing was sent" is not true. What came of it is asked by the proof
        gone = result
        if result.get("opened") or result.get("menu") or isinstance(result.get("back"), list) and result["back"]:
            saw = True
        else:
            saw = watch.saw(.6)
        if saw is True:
            if route != "behind":
                remember(hwnd, control, route)
            return result
        if saw is not False:
            break
    if last is None:
        return None
    if gone and not last["ok"]:
        return gone
    return dict(last, ok=False, text="I couldn't see that take effect, so I stopped.", back=None)


def menu_window(window, before):
    """One new titled window, not a tooltip, other document, or another program.
    A Windows file picker can run on a separate thread; GTK may omit the owner."""
    hwnd = window.at["window_id"]
    front = u.GetForegroundWindow()
    new = [(t, h) for h in knobs.tops(window.at["pid"]) if h not in before and h != hwnd
           and not u.GetWindowLongW(h, -20) & 0x80  # tool windows include GTK's transient tooltip
           and (native.home(h) == hwnd or native.part_of(h, hwnd)
                or h == front and native.keep_focus.identity(h) == native.keep_focus.identity(hwnd))
           and (t := native.title(h))]
    return new[0] if len(new) == 1 else None


def menu_result(window, step, before, check):
    """A command is not evidence that it opened the dialog. In particular,
    an error or update window isn't a Replace dialog or the PDF options."""
    path = step["path"]
    expected = None
    if step.get("id") is None and path:
        if getattr(window, "menu_tab", None):
            expected = knobs.flat(window.menu_tab)
        elif knobs.replace_dialog(window, path):
            expected = "Replace"
        elif (knobs.bare(knobs.flat(path[-1])) == "export as pdf"
              and native.kind(window.at["window_id"]) == "SALFRAME"):
            expected = "PDF Options"

    def look():
        check()
        opened = menu_window(window, before)
        if not expected or opened and knobs.flat(opened[0]) == expected.casefold():
            return opened

    # A native WM_COMMAND returns before the receiver has even read it.
    pending = getattr(window, "menu_pending", False) or path and str(path[-1]).endswith(("...", "…"))
    opened = knobs.until(look, 2 if expected else 1 if pending else 0)
    if expected and not opened:
        raise ValueError(f"I tried that once but couldn't see {expected} open. Check the window before trying again.")
    return opened


def choose(me, window, step, check, confirm):
    """Keep native background commands. Fall through only on definite non-delivery:
    no amount of waiting or looking at a still picture makes a second Enter safe."""
    import menukeys
    import popup
    hwnd, path = window.at["window_id"], step["path"]
    painted = (getattr(window, "blind", False) or getattr(window, "canvas", None)) and way(hwnd, "mouse") == "front"
    if painted and (step.get("id") is not None or getattr(me, "popped", None) == (hwnd, path[0])):
        return me.knob(popup.choose, me, window, path, step.get("id"), step.get("drops"), None, confirm)
    result = me.knob(knobs.menu, window, path, window.rows.get(step.get("id")), check)
    if not result["ok"] or result["back"] is not None:
        return result
    if step.get("id") is not None:
        return dict(result, ok=False, text="I couldn't read that control's menu.")
    identity = native.keep_focus.identity(hwnd)
    preferred_route = preferred(hwnd, "menu")
    if preferred_route not in ("keys", "msaa", "front") or me.guest:
        result = me.menu_driver(window, path, check)
        if not menukeys.refused(result) or me.guest:
            return result

    def still():
        check()
        if (identity[1] != window.at.get("pid") or native.keep_focus.identity(hwnd) != identity
                or not available(hwnd)):
            raise ValueError("The window changed, so I stopped.")

    def foreground():
        still()
        eyes = getattr(window, "eyes", None)
        if preferred_route != "front" or not eyes or not popup.can_open(window, path):
            done = menukeys.choose(me, window, path, still, confirm, preferred_route)
            if done is not None:
                return done
        if eyes and popup.can_open(window, path):
            done = popup.choose(me, window, path, None, False, still, confirm)
            remember(hwnd, "menu", "front")
            return done
        raise ValueError("I couldn't find a readable menu bar in that window.")
    return me.knob(foreground)


def available(hwnd):
    import sent
    return not gaming.closed(hwnd) and not sent.BOOK.shut(hwnd) and u.IsWindowEnabled(hwnd)


def press(me, window, row, behind, check, painted=None, usual=None):
    """One stable, named control. A native menu is usable only with one exact command. usual: how it is pressed where the other ways are not tried."""
    hwnd, role = window.at["window_id"], row["role"]
    label = knobs.bare(knobs.flat(row.get("label")))
    if (not label or role not in ("Button", "TabItem", "MenuItem", "Text", "Word") or row.get("is_password")
            or not painted and not knobs.frame(row) or native.kind(hwnd).startswith(("SAL", tk.KIND))
            or not available(hwnd)):
        return (usual or behind)()
    identity = native.keep_focus.identity(hwnd)
    if not identity[1] or identity[1] != window.at.get("pid", identity[1]):
        return dict(ok=False, text="The window changed.", ms=0)

    def still():
        check()
        if native.keep_focus.identity(hwnd) != identity or not available(hwnd):
            raise ValueError("The window changed, so I stopped.")
        if painted:
            same = window.sight.same_target(window, row)
        else:
            el = knobs.element(window, row)
            same = el and el.CurrentIsEnabled and not el.CurrentIsOffscreen
        if not same:
            raise ValueError("The control changed, so I left it alone.")

    def menu():
        if not u.GetMenu(hwnd):
            return None
        paths = [p for p in knobs.commands(hwnd, 2000) if len(p) > 1 and knobs.flat(p[-1]) == label]
        if len(paths) != 1 or me.risk(dict(do="menu", path=paths[0]), window):
            return None
        def choose():
            still()
            return knobs.bar(hwnd, paths[0], window, still)
        r = me.knob(choose)
        return r if not r["ok"] or r["back"] is not None else None

    def real():
        if painted:
            args = painted
        else:
            l, t, r, b = knobs.frame(row)
            x, y = corner(hwnd)
            args = dict(x=(l + r) / 2 - x, y=(t + b) / 2 - y)
        return front(me, window, "click", args, still)

    return ladder(hwnd, ("paint:" if painted else "press:") + role, check, behind, menu, real) or dict(ok=False, text="I couldn't see that control clearly.", ms=0)


# ---- did anything come of it -------------------------------------------------------
class Watch:
    """The window's picture before, and whether it is another one afterwards."""

    def __init__(self, hwnd):
        self.hwnd = hwnd
        self.was = self.looks()
        self.before = self.shot()
        time.sleep(.02)
        self.moves = self.differs(self.before)          # what moves by itself says nothing

    def looks(self):
        """Selections, title, status bar, clipboard sequence and dialogs. Never clipboard contents."""
        all_ = chords.looks(self.hwnd)
        return all_[0], all_[3:], u.GetClipboardSequenceNumber()

    def shot(self):
        import strokes
        try:
            return strokes.picture(self.hwnd)[0]
        except (Trouble, ValueError, OSError):
            return None

    def differs(self, old):
        now = self.shot()
        import strokes
        return None if now is None or old is None or now.shape != old.shape else strokes.changed(now, old, 24)

    def saw(self, wait=.4):
        def changed():
            if not u.IsWindow(self.hwnd) or self.looks() != self.was:
                return True
            new = self.differs(self.before)
            if new is None:
                return "hidden"                 # a resize or lost capture isn't proof of delivery
            if self.moves is not None and self.moves.shape == new.shape:
                if self.moves.mean() > .3:          # a video: there is no telling
                    return "moving"
                new &= ~self.moves
            wide = new.any(axis=0).sum()
            return bool(wide > 3 and new.sum() >= 14)               # narrower is only the cursor blinking
        return chords.until(changed, wait)


def watched(hwnd, what, how, do):
    """Do it, look whether anything came of it, and keep that for the next time. Only for the kinds that can be deaf."""
    if not suspect(hwnd):
        do()
        return True
    watch = Watch(hwnd)
    do()
    if how == "front":
        time.sleep(.08)                         # its title bar takes a moment to look asleep again, and that is not what the key did
    saw = watch.saw(.15 if TOOLS.fullmatch(native.kind(hwnd)) else .4)
    if saw in (True, False):                    # else there was no telling
        learn(hwnd, what, how, saw)
    return saw is True                         # a video that was moving already says nothing about the press


# ---- told --------------------------------------------------------------------------
class told:
    """The window hears that it has the keyboard, unless it really has it, and that it is gone again afterwards."""

    def __init__(self, hwnd):
        self.hwnd, self.lie = hwnd, u.GetForegroundWindow() != hwnd

    def say(self, message, a=0):
        return u.SendMessageTimeoutW(self.hwnd, message, a, 0, 2, 800, c.byref(c.c_size_t()))

    def __enter__(self):
        if self.lie and not self.say(7):
            raise ValueError(chords.BUSY)

    def __exit__(self, *_):
        if self.lie and u.GetForegroundWindow() != self.hwnd:           # he can have gone there meanwhile
            self.say(8)
            if his := beside(self.hwnd):        # another window of this program is where he works, and it would think now that he left
                u.SendMessageTimeoutW(chords.focus(his) or his, 7, 0, 0, 2, 800, c.byref(c.c_size_t()))


def beside(hwnd):
    """The window he is in, if it is another one of the same program and shares its keyboard."""
    his = u.GetForegroundWindow()
    return his if his and his != hwnd and u.GetWindowThreadProcessId(his, None) == u.GetWindowThreadProcessId(hwnd, None) else None


def strike(hwnd, held, *codes):
    """Keys as they come from a keyboard, one after the other: ctrl goes down first, because some programs keep their own list of what is held. Only that window's thread sees any of it."""
    at, me, them = chords.focus(hwnd) or hwnd, c.windll.kernel32.GetCurrentThreadId(), u.GetWindowThreadProcessId(hwnd, None)
    if not u.AttachThreadInput(me, them, True):
        raise ValueError("that window does not take keys right now")
    was, now = (c.c_ubyte * 256)(), (c.c_ubyte * 256)()
    alt = "alt" in held and "ctrl" not in held

    def go(key, down):
        for k in {17: (17, 0xA2), 16: (16, 0xA0), 18: (18, 0xA4)}.get(key, (key,)):
            now[k] = 0x80 * down
        u.SetKeyboardState(now)
        how = 1 | u.MapVirtualKeyW(key, 0) << 16 | (1 << 24) * (key in FAR) | alt << 29 | (0 if down else 3 << 30)
        chords.post(at, (0x104 if alt else 0x100) + (not down), key, c.c_long(how).value)

    def settle():
        if not chords.settled(hwnd, 3000):          # ctrl stays held until it has looked, or a bare letter would arrive
            raise ValueError("the program did not answer, so nobody knows whether that arrived. Look before you do it again")
    try:
        u.GetKeyboardState(was)
        try:
            for h in held:
                go(chords.HELD[h][0], True)
            held and settle()
            for code in codes:
                go(code, True)
                try:
                    len(codes) > 1 or settle()      # a program that looks once in a while which keys are down has to see it down
                finally:
                    go(code, False)
            settle()
        finally:                                    # also when it did not answer in time: else ctrl stays down in there, and his next letters are shortcuts
            for h in held:
                go(chords.HELD[h][0], False)
        held and settle()
    finally:
        u.SetKeyboardState(was)
        u.AttachThreadInput(me, them, False)


def text(hwnd, words, check=lambda: None):
    """As letters where they are taken for certain. Elsewhere a to z, digits and spaces go as keys, of which Windows makes the letters for those that want them. The rest goes as letters
    there, too: on many keyboards ' and ^ wait for the next letter."""
    sure, run, shifted, sent = TOOLS.fullmatch(native.kind(hwnd)), [], False, 0
    keyboard = u.GetKeyboardLayout(u.GetWindowThreadProcessId(hwnd, None))             # that window's, which can be another one than here
    at = chords.focus(hwnd) or hwnd
    if "EDIT" in native.kind(at).upper() and u.GetWindowLongW(at, -16) & 0x20:
        raise ValueError("that is a password box, which is his to fill in")

    def out():
        if run:
            check()
            strike(hwnd, ("shift",) if shifted else (), *run)
            run.clear()
    for ch in words.replace("\r\n", "\n"):
        key = {"\n": 13, "\t": 9}.get(ch) or (-1 if sure or not re.fullmatch("[A-Za-z0-9 ]", ch) else u.VkKeyScanExW(ch, keyboard))
        if key & 0x600 or key & 0xFF == 0xFF:
            out()
            raw = ch.encode("utf-16-le")
            for i in range(0, len(raw), 2):
                chords.post(chords.focus(hwnd) or hwnd, 0x102, raw[i] | raw[i + 1] << 8, 1)
            sent += 1
            if sent % 500 == 0:                 # Windows keeps 10,000 for a window and drops the rest
                check()
                if not chords.settled(hwnd, 3000):
                    raise ValueError("the program stopped answering in the middle of the text. Look how far it came before you do it again")
            continue
        if bool(key & 0x100) != shifted or len(run) > 15:
            out()
            shifted = bool(key & 0x100)
        run.append(key & 0xFF)
    out()


def click(hwnd, x, y):
    """x, y: a place on the screen."""
    part, p = knobs.under(hwnd, x, y) or hwnd, w.POINT(x, y)
    u.ScreenToClient(part, c.byref(p))
    for message, down in ((0x200, 0), (0x201, 1), (0x202, 0)):
        chords.post(part, message, down, (p.y & 0xFFFF) << 16 | p.x & 0xFFFF)
        time.sleep(.01)


def corner(hwnd):
    """Where the driver counts from: the window without its shadow."""
    box = w.RECT()
    if c.windll.dwmapi.DwmGetWindowAttribute(w.HWND(hwnd), 9, c.byref(box), c.sizeof(box)):
        raise ValueError("Windows could not locate that window. Look again.")
    return box.left, box.top


def checked_point(hwnd, args):
    """The window can move while it wakes up or comes to the front."""
    left, top = corner(hwnd)
    point = left + round(args["x"]), top + round(args["y"])
    why = native.unsafe_point(hwnd, *point)
    for _ in range(4):                          # a program that draws a lot can leave the question lying for a moment
        if not why.startswith("Windows could not"):
            break
        time.sleep(.2)
        why = native.unsafe_point(hwnd, *point)
    if why:
        raise ValueError(why)
    return point


@letup.clear
def send(tool, args, check=lambda: None):
    """press_key, hotkey, type_text and click for such a window, told first. Raises a ValueError when it did not go."""
    hwnd = args.get("window_id") or args["target"]["window_id"]
    if closed := gaming.closed(hwnd):
        raise ValueError(closed)
    if not u.IsWindowEnabled(hwnd):
        raise ValueError("a dialog of this program is open and has to be answered first")
    if not chords.awake(hwnd):
        raise ValueError(chords.BUSY)
    chords.typing(beside(hwnd) or hwnd)
    with told(hwnd):
        if tool == "click":
            check()                             # the window may have taken a while to wake up
            point = checked_point(hwnd, args)
            check()
            click(hwnd, *point)
        elif tool == "type_text":
            check()
            text(hwnd, args["text"], check)
        else:
            held, last = chords.read(args.get("key") or "+".join(args["keys"]))
            sign = dict(plus="+", minus="-").get(last, last)
            if not held and len(sign) == 1 and not sign.isalpha() and chords.scan(hwnd, sign) & 0x700:         # + on most keyboards, a digit on a French one: as a bare key it would be another sign
                check()
                text(hwnd, sign, check)
            else:
                keys = chords.number(held, last, hwnd)
                check()
                strike(hwnd, *keys)
            return
        chords.settled(hwnd)


def quiet(check, wait=15, mouse=False):
    """A lent foreground window needs an idle pointer as well as released keys."""
    keys = [k for k in range(1, 255) if k not in (3, *chords.MODS)]
    down = lambda: any([native.since(k, "deaf", u.GetAsyncKeyState) for k in keys]) or any(u.GetAsyncKeyState(k) & 0x8000 for k in chords.MODS)      # all of them are asked, or an old press would count at the next look
    down()
    since = begun = time.perf_counter()
    while time.perf_counter() < since + .5:
        check()
        time.sleep(.03)
        if down() or mouse and native.untouched() < .1:
            since = time.perf_counter()
            if since > begun + wait:
                if mouse:
                    raise ValueError("You're using the mouse or keyboard, so I'll leave it to you.")
                raise ValueError("he is typing right now, and this program hears keys and presses only while it is in front, so nothing was sent. Try again when he stops")


def idle(check):
    """Before bringing up a window outside lend()."""
    gaming.keys_free()
    if native.untouched() < .5:
        try:
            quiet(check, 1.2, True)
        except ValueError as e:
            raise Trouble(str(e)) from e


# ---- the way for one press ----------------------------------------------------------
def lend(me, window, what, act, keys=False, *, menu=False):
    """The window comes to the front, act(hand) has his real keyboard and mouse for a moment, and his window and his mouse are back straight after. Never while he types.
    His input stops the action immediately. keys: put the pointer over the intended part first."""
    hwnd, mouse = window.at["window_id"], w.POINT()

    def go():
        if not writing.bar.wait(me.check, told=lambda: me.emit("front", text="I go on as soon as you have sent or finished what you are writing.")):
            raise ValueError(writing.NOT_YET)
        if native.untouched() < .5:
            was = Watch(hwnd)
            quiet(me.check, 1.2, True)
            if was.saw(0) is True:                      # what he said yes to, or what was read, may be something else by now
                raise ValueError("he was typing, and the window changed until he stopped, so nothing was sent. Look at it again")
        gaming.keys_free()
        if u.GetForegroundWindow() != hwnd and (first(hwnd) or native.untouched() < 5 and getattr(me, "lent", None) != (hwnd, getattr(me, "goal", ""))):       # he is at work elsewhere, so he hears of it in every request
            who = "LibreOffice" if native.kind(hwnd).startswith("SAL") else re.sub(r"(?i)\.exe$|[_-]v?\d.*", "", window.app or "").strip().capitalize() or native.title(hwnd)
            me.emit("front", text=f"{who} hears keys and clicks only while it is in front. I bring it up for a moment, and then you are back where you were.")
        me.lent = hwnd, getattr(me, "goal", "")
        own = itself(hwnd)
        u.GetCursorPos(c.byref(mouse))
        his, mine = (mouse.x, mouse.y), None
        with native.keep_focus(hwnd, lambda **at: me.hands.call("bring_to_front", **at)) as focus:
            me.check()                         # restoring the user's focus on exit is cleanup, not a new job effect
            up = me.hands.call("bring_to_front", **window.at)
            if not up["ok"]:                    # Windows may refuse, and real keys go to whatever is in front
                raise ValueError("this program hears that only while it is in front, and Windows kept another window there, so nothing was sent. He can click into it once")
            me.check()
            with physical.Session(hwnd, me.check, own=own or menu) as hand:
                if hand.where() != his:
                    raise ValueError("You moved the mouse, so I left it to you.")
                try:
                    spot = None
                    if keys and own:
                        import popup
                        spot = popup.spot(me, hwnd, his, focus.before == hwnd)
                    if spot and spot != his:
                        hand.move(*spot, target=True)
                        hand.pause(.05)
                    act(hand)
                finally:
                    mine = hand.where()
                    if mine != his and mine == hand.at and not hand.backend.interrupted:
                        u.SetCursorPos(*his)
        me.focus_ms += focus.ms
        if not focus.back:
            me.emit("focus", lost=True)

    return outcome(me.knob(watched, hwnd, what, "front", go))


def front(me, window, tool, args, verify=None):
    """A real key or a real press, for a program that hears nothing else."""
    hwnd, press, progress, looks = window.at["window_id"], tool in ("click", "fill"), None, []

    def act(hand):
        nonlocal progress
        looks.clear()
        own = itself(hwnd) and tool in ("click", "fill", "press_key", "hotkey")
        if own:
            import popup
        if press:
            if verify:
                verify()
            point = checked_point(hwnd, args)
            if not tk.on_top(hwnd, point) and not (own and hand.backend.ours(u.GetAncestor(u.WindowFromPoint(w.POINT(*point)), 2))):
                raise ValueError("another window lies over that place, so nothing was pressed. That window has to be moved or closed first")
            me.check()
            if own and not args.get("field"):
                hand.move(*point, target=True)
                hand.pause(.09)
        if own and tool != "fill":
            looks.append(popup.whole(hwnd))
        if tool == "fill" and (field := args.get("field")):
            import paintbox
            if not getattr(me, "into", False) or not window.sight.same_target(window, field):
                raise ValueError("The box changed, so nothing was typed.")
            progress = paintbox.fill(hand, window, point, field, args["text"])
        elif tool == "fill":                      # twice opens a box that is a slider at the first press, and marks a word in any other
            hand.click(*point, count=2)
            hand.pause(.15)
            if not own and not getattr(me, "into", False):
                raise ValueError("that box cannot be filled in from here")
            hand.chord([17, 65])
            hand.pause(.05)
            progress = hand.plain(args["text"])
            hand.pause(.05)
            hand.chord([13 if name(hwnd).startswith("blender") else 9])        # so it is taken over. Enter could answer the whole dialog elsewhere, and Blender has no such thing
            hand.pause(.12)
        elif press:
            hand.click(*point)
        elif tool == "scroll":
            x, y = hand.where()
            for _ in range(max(1, min(20, args.get("amount", 3)))):
                hand.scroll(x, y, 120 if args.get("direction") == "up" else -120)
        elif tool == "type_text":
            try:
                state = hand.backend.text_state()
                if itself(hwnd) and state.text is None:         # Godot shows where its cursor is, and it does not follow each letter
                    import popup
                    if not (state.caret or getattr(me, "into", False) or popup.writes(hwnd, window.eyes, hand.pause)):
                        raise ValueError("no text box is open in there, and a letter would be a command. Nothing was typed. Click into the box first, with set where it is listed as an Edit")
                    progress = hand.plain(args["text"])
                    hand.pause(.12)
                else:
                    progress = hand.text(args["text"])
            except BaseException:
                progress = hand.progress
                if progress is not None:
                    me.report = "\n".join(filter(None, (getattr(me, "report", ""), progress.describe())))
                raise
        elif tool in ("press_key", "hotkey"):
            parsed = chords.read(args.get("key") or "+".join(args["keys"]))
            if not parsed:
                raise ValueError("that foreground key is not supported, so nothing was sent")
            modifiers, code = chords.number(*parsed, hwnd)
            hand.chord([chords.HELD[key][0] for key in ("ctrl", "alt", "shift", "win") if key in modifiers] + [code])
        else:
            raise ValueError("that action has no confirmed foreground delivery")
        if own and tool != "fill":
            with contextlib.suppress(Trouble):  # Enter closed it, as Godot's Command Palette does: the press went out, and there is no more to see here
                looks.append(popup.settle(hwnd, looks[0], .5, hand.pause))
    before = set(knobs.tops(owner(hwnd))) if itself(hwnd) else None
    result = lend(me, window, "mouse" if press or tool == "scroll" else "keys", act, keys=not press)
    if progress is not None:
        result["data"] = dict(result.get("data") or {}, input=vars(progress))
    if len(looks) == 2 and tool != "fill" and result["ok"] and u.IsWindow(hwnd):
        import popup
        if box := popup.came(*looks):
            time.sleep(.25)
            if popup.gone(*looks, popup.whole(hwnd), box) and len(names := [n for n, _ in popup.lines(looks[1], box, window.eyes)]) > 1:
                result.update(back=None, menu=names)            # it was open, and closed when his mouse left it
    if before is not None and result["ok"] and (new := [(t, h) for h in knobs.tops(owner(hwnd) or window.at.get("pid")) if h not in before and (t := native.title(h))]):
        result.update(back=None, opened=new[0])             # what the press brought up is a window of its own, and nothing changed in this one
    return result


def unsent(r):
    """Did it send nothing, because this window takes that only while it is in front? Then it can be done there. When the press had begun already ("unverifiable"), it may have arrived, and is never done again."""
    d = r.get("data") or {}
    return not r["ok"] and d.get("effect", "refused") == "refused" and ("Background delivery is not available" in r["text"] or d.get("code") == "background_unavailable")


def quiet_call(me, window, tool, args):
    """The driver. LibreOffice brings itself to the front at a press, so there his window gets the keyboard back."""
    if not native.kind(window.at["window_id"]).startswith("SAL"):
        return me.hands.call(tool, **args)
    import libre
    return libre.quietly(window.at["window_id"], libre.bringer(window), lambda: me.hands.call(tool, **args))


def deliver(me, window, tool, args):
    """What the driver does with a normal window, and with a deaf one what reaches it."""
    hwnd, what = window.at["window_id"], "mouse" if tool in ("click", "fill") else "keys"
    if tool == "fill" and args.get("field"):
        return front(me, window, tool, args)
    how = way(hwnd, what)
    if tool in ("press_key", "hotkey") and not chords.read(args.get("key") or "+".join(args["keys"])):          # the menu key and the like, which only the driver knows
        how = None
    if native.kind(hwnd) == terminal.MINTTY and (tool == "type_text" or tool != "click" and terminal.pressed(args.get("keys") or [args.get("key")])):         # Git Bash takes these as letters, see terminal.py
        how = None
    if how == "front":
        return front(me, window, tool, args)
    if how and TOOLS.fullmatch(native.kind(hwnd)):          # nothing to find out, so nothing to wait for
        return dict(me.knob(send, tool, args, me.check), back=None)
    if how:
        return outcome(me.knob(watched, hwnd, what, how, lambda: send(tool, args, me.check)))
    me.check()
    r = quiet_call(me, window, tool, args)
    if unsent(r) and not terminal.WINDOW.match(native.kind(hwnd)):         # nothing was sent: this window only takes that while it is in front, as its menus do
        gaming.keys_free()
        return front(me, window, tool, args)
    return r


# ---- longer texts ----------------------------------------------------------------
MOVED = "the cursor went to another box while I was typing, so I stopped. Look how far the text came"


def box(hwnd):
    """An editor with its own way to take a line break. In a dialog the line break can press a button, so not there."""
    at = chords.focus(hwnd)
    if not at:                                  # he is in another window. With two boxes nobody knows which one is meant
        at = chords.only(hwnd) if sum("EDIT" in native.kind(h).upper() and bool(u.IsWindowVisible(h)) for h in knobs.children(hwnd)) == 1 else None
    if not at or native.kind(hwnd) == "#32770" or not u.IsWindowEnabled(at):
        return None
    kind = native.kind(at)
    if kind == "Scintilla":
        return at
    return at if re.fullmatch(r"(?i)edit|richedit\w*", kind) and u.GetWindowLongW(at, -16) & 0x824 == 4 else None          # several lines, no password, and not only to read


def into(hwnd, at, words, check=lambda: None):
    """Each letter is handed over and taken before the next one goes, the line break as well. The driver sends that one as a key, and Windows puts what it makes of a key behind the letters that still wait:
    the new line came up to twenty letters late. On a slow PC pieces of the text came twice that way. A stop holds within sixteen letters. False: this box takes nothing that way, and nothing was typed."""
    def state():
        return knobs.send(at, 0xE, wait=5000), knobs.send(at, 0xB0, wait=5000)

    def hand(units):
        out = c.c_size_t()
        for x in units:
            if editor and x in (9, 13):
                # Scintilla accepts the suggested word INSTEAD of the tab or line break, even for its own commands.
                knobs.send(at, 2101, wait=5000)            # SCI_AUTOCCANCEL
                knobs.send(at, 2327 if x == 9 else 2329, wait=5000)   # SCI_TAB, SCI_NEWLINE (this document's line endings)
            elif not u.SendMessageTimeoutW(at, 0x102, x, 1, 2, 5000, c.byref(out)):
                return False
        return True
    letters = words.replace("\r\n", "\r").replace("\n", "\r")
    if not letters:
        return True
    if closed := gaming.closed(hwnd):
        raise ValueError(closed)
    if not chords.awake(at):
        raise ValueError(chords.BUSY)
    editor = native.kind(at) == "Scintilla"
    if editor:
        document = knobs.send(at, 2357)          # SCI_GETDOCPOINTER: changing tabs can keep the same control
        if not document or knobs.send(at, 2140):  # SCI_GETREADONLY
            raise ValueError("this editor has no writable document")
    was, some = state(), 1                      # the first one alone shows whether it takes them
    n = 0
    while n < len(letters):
        check()
        if not u.IsWindowEnabled(hwnd):
            raise ValueError("a dialog of this program has opened while I was typing, so I stopped. Look how far the text came")
        if chords.focus(hwnd) not in (None, at) or editor and knobs.send(at, 2357) != document:
            raise ValueError(MOVED)
        raw = letters[n:n + some].encode("utf-16-le")
        if not letgo.ask(hand, [raw[i] | raw[i + 1] << 8 for i in range(0, len(raw), 2)]):
            raise ValueError("the program stopped answering in the middle of the text. Look how far it came before you do it again")
        if not n and state() == was:
            if editor:
                raise ValueError("the editor did not show the first letter, so I stopped rather than type it twice")
            return False
        n, some = n + some, 16
    return True


def outcome(r):
    """What the brain hears of it: that nothing was seen, if so."""
    return dict(r, back=f"that {chords.UNKNOWN}" if r["ok"] and not r["back"] else None)
