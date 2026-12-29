"""Programs that take a key or a press in the background without a word, and do nothing with it.

Two ways reach them, and which one is chosen before the first press, from the kind of window it is:
- told: the message goes to the window as everywhere else, but it is told first that it has the keyboard, and afterwards that it is gone again. Most of them only wait for that.
  Nothing moves, and the real keyboard stays where he types;
- front: the window comes to the front for a moment, gets a real key or a real press, and what he had in front comes back (pilot.py does that, never while he types).
  Programs that ask Windows themselves which keys are down hear nothing else.
A key that may have worked is never sent a second time from here. Whether anything came of it is looked up in the window, and data/deaf.json keeps which way was seen to work for
that program and which one was not, so that the next request goes the right way at once.
"""
import ctypes as c
import json
import mmap
import re
import time
from pathlib import Path

import chords
import gaming
import knobs
import leases
import native
import privacy
import physical
import terminal
import tk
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
only = set()                    # (window, process) of those that threw out what did not come from a keyboard or a mouse. For all mates, as long as TerpPilot runs
# What such a window says then. It has to speak of real input or of being in front: "Rejected" alone can be about the entry itself.
REFUSES = re.compile(r"(?i)\b(?:reject|refus|den(?:y|ied)|ignor|only|must|use|need|requires?)\w*\b.{0,60}\b(?:(?:real|actual|physical|hardware|genuine)\b.{0,20}\b(?:mouse|clicks?|keyboard|keys?|typing|typed|input)|(?:in (?:the )?front|foreground))\b")
files = {}                      # what was found in a program's file, by its path


def itself(hwnd):
    """Does this program read the keyboard and the mouse itself? Its own file names what it asks Windows for."""
    file = privacy.file(owner(hwnd))
    if file and file not in files:
        files[file] = False
        try:
            with open(file, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as all_:
                has = lambda name: all_.find(name, 0, 64 << 20) >= 0          # a game of 200 MB is not read as a whole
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
    if real(hwnd):
        return "front"
    kind, what, short = native.kind(hwnd), "keys" if what == "shortcut" else what, what == "shortcut"
    if TOOLS.fullmatch(kind):
        if kind.startswith("WindowsForms") and short or kind.startswith(("WindowsForms", "HwndWrapper")) and what == "mouse":
            return None                         # WinForms hears shortcuts anyway, and buttons in both are pressed by their name
        if not short and what == "keys" and not kind.startswith(("WindowsForms", "HwndWrapper")):
            return None                         # Qt, SDL and GLFW take single keys and letters as they are; only what is held gets lost
        return "front" if short and chords.SHY.search(kind) and not chords.focus(hwnd) else "told"
    if not suspect(hwnd):
        return None
    has = points(hwnd, what)
    if not has and itself(hwnd):
        return "front"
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
        """Title, status bar and dialogs. Not where the cursor is: being told that it has the keyboard moves that."""
        all_ = chords.looks(self.hwnd)
        return all_[0], all_[4:]

    def shot(self):
        import strokes
        try:
            return strokes.picture(self.hwnd)[0]
        except (Trouble, ValueError, OSError):
            return None

    def differs(self, old):
        now = self.shot()
        return None if now is None or old is None or now.shape != old.shape else abs(now.astype("i2") - old).max(axis=2) > 24

    def saw(self, wait=.4):
        def changed():
            if not u.IsWindow(self.hwnd) or self.looks() != self.was:
                return True
            new = self.differs(self.before)
            if new is None:                     # no picture before: it is minimised, or shows itself to nobody. Else it has another size now
                return "hidden" if self.before is None else True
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
    c.windll.dwmapi.DwmGetWindowAttribute(w.HWND(hwnd), 9, c.byref(box), c.sizeof(box))
    return box.left, box.top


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
            left, top = corner(hwnd)
            check()                             # the window may have taken a while to wake up
            click(hwnd, left + round(args["x"]), top + round(args["y"]))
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


def quiet(check, wait=15):
    """Until he is not typing and holds no mouse button: what he presses while another window is in front would go there. Moving the mouse is no harm."""
    keys = [k for k in range(1, 255) if k not in (3, *chords.MODS)]
    down = lambda: any([native.since(k, "deaf", u.GetAsyncKeyState) for k in keys]) or any(u.GetAsyncKeyState(k) & 0x8000 for k in chords.MODS)      # all of them are asked, or an old press would count at the next look
    down()
    since = begun = time.perf_counter()
    while time.perf_counter() < since + .5:
        check()
        time.sleep(.03)
        if down():
            since = time.perf_counter()
            if since > begun + wait:
                raise ValueError("he is typing right now, and this program hears keys and presses only while it is in front, so nothing was sent. Try again when he stops")


# ---- the way for one press ----------------------------------------------------------
def front(me, window, tool, args):
    """A real key or a real press, for a program that hears nothing else. Never while he types, and his window and his mouse are back straight after. me: the planner."""
    import rooms                                # it needs this one
    if rooms.inside():
        return rooms.front(me, window, tool, args)
    hwnd, mouse, press = window.at["window_id"], w.POINT(), tool == "click"

    progress, crew = None, leases.HERE.crew                  # with others at work keep_focus waits for his pause, and only as long as he wants

    def go():
        nonlocal progress
        if not crew and native.untouched() < .5:
            was = Watch(hwnd)
            quiet(me.check)
            if was.saw(0) is True:                      # what he said yes to, or what was read, may be something else by now
                raise ValueError("he was typing, and the window changed until he stopped, so nothing was sent. Look at it again")
        gaming.keys_free()
        if u.GetForegroundWindow() != hwnd and first(hwnd):
            who = re.sub(r"(?i)\.exe$", "", window.app or "") or native.title(hwnd)
            me.emit("front", text=f"{who} hears keys and clicks only while it is in front. I bring it up for a moment, and then you are back where you were.")
        done = 0
        while True:
            ready = physical.Session(hwnd, me.check) if crew else None
            try:
                ready and ready.prepare()
                moment(ready, done)
            finally:
                ready and ready.drop()
            if not (crew and progress is not None and tool in ("type_text", "fill")) or (done := done + progress.delivered) >= len(physical.tidy(args["text"])):
                break
        if crew and progress is not None:
            progress.requested = progress.delivered = done
            progress.verified = done if progress.exact else progress.verified

    def moment(ready, done):
        nonlocal progress
        u.GetCursorPos(c.byref(mouse))
        with native.keep_focus(hwnd, lambda **at: me.hands.call("bring_to_front", **at)) as focus:
            me.check()                         # restoring the user's focus on exit is cleanup, not a new job effect
            if focus.turn and focus.turn.pressed():
                raise ValueError(leases.PRESSED)
            up = dict(ok=u.GetForegroundWindow() == hwnd) if focus.turn and focus.turn.watch else me.hands.call("bring_to_front", **window.at)          # its helper has done it
            if not up["ok"]:                    # Windows may refuse, and real keys go to whatever is in front
                raise ValueError("this program hears that only while it is in front, and Windows kept another window there, so nothing was sent. He can click into it once")
            me.check()
            if tool == "fill" and not done and not tk.on_top(hwnd, args["at"]):
                raise ValueError("another window lies over that box, so nothing was typed. That window has to be moved or closed first")
            if press:
                left, top = corner(hwnd)
                if not tk.on_top(hwnd, (left + round(args["x"]), top + round(args["y"]))):
                    raise ValueError("another window lies over that place, so nothing was pressed. That window has to be moved or closed first")
            me.check()
            with ready or physical.Session(hwnd, me.check) as hand:
                if tool == "whole":
                    args["do"](hand, focus)
                elif press:
                    hand.click(left + round(args["x"]), top + round(args["y"]))
                    hand.move(mouse.x, mouse.y)
                elif tool in ("type_text", "fill"):
                    try:
                        if tool == "fill" and not done:
                            hand.click(*args["at"])
                            hand.move(mouse.x, mouse.y)
                            hand.chord([17, 65])
                        if crew:
                            hand.deadline = time.monotonic() + leases.MOMENT
                        # his Ctrl+V is handed on at once when he comes back, and must not find a text of ours
                        by = dict(method="keys") if focus.turn and "\n" not in args["text"] else {}
                        progress = hand.text(physical.tidy(args["text"])[done:] if crew else args["text"], **by)
                    except BaseException:
                        progress = hand.progress
                        if progress is not None:
                            progress.requested, progress.delivered, progress.verified = progress.requested + done, progress.delivered + done, progress.verified + done * progress.exact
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
        me.focus_ms += focus.ms
        if not focus.back:
            me.emit("focus", lost=True)
    result = outcome(me.knob(watched, hwnd, "mouse" if press or tool == "whole" else "keys", "front", go))
    if progress is not None:
        result["data"] = dict(result.get("data") or {}, input=vars(progress))
    return result


def fill(me, window, row, text):
    """A box that lets no other program write in it, and takes only what comes from a keyboard: a click into it, all of it marked, and the text as keys."""
    f = row["frame"]
    return front(me, window, "fill", dict(at=(round(f["x"] + f["w"] / 2), round(f["y"] + f["h"] / 2)), text=text))


def real(hwnd):
    """Does this window take only a real keyboard and a real mouse, as was seen before?"""
    return (hwnd, owner(hwnd)) in only


def refused(window, before):
    """Does the window say, since these texts stood in it, that it wants a real press?"""
    return next((t for t in texts(window) - before if REFUSES.search(t)), "")


def texts(window):
    return {str(r[k]) for r in window.rows.values() for k in ("label", "value") if r.get(k)} | set(getattr(window, "labels", ()))


TRIES, SHORT = 3, 160           # how many pauses of his it may take; letters that go in the same moment as the press


def whole(me, window, boxes, button=None, look=None):
    """All of it in one moment in front: look, write what is missing, look again, press, and his mouse back to the pixel.
    boxes: (role, name, text). button: the row to press. look: reads the window as it is now, apart from what the brain has seen.
    His first key ends the moment. As long as nothing was pressed it begins anew in his next pause, and what stood half written is written over. Once the button went down, never again.
    Gives {"ok", "sent"}: sent, and nobody knows what came of it, is for the brain to look at."""
    hwnd, state = window.at["window_id"], dict(sent=False, broke=False, wrote=False)
    of = lambda row: (row["role"], row.get("label"))
    if button:
        left, top = corner(hwnd)
        spot = button["frame"]["x"] - left, button["frame"]["y"] - top

    def one(rows, what):
        hits = [r for r in rows if of(r) == what and r.get("frame")]
        if len(hits) > 1 and button and what == of(button):         # two of that name: the one that stands where it stood
            left, top = corner(hwnd)
            hits = [r for r in hits if (r["frame"]["x"] - left, r["frame"]["y"] - top) == spot]
        if len(hits) != 1:
            raise ValueError(f"{what[1]!r} is not there any more, or not certain, so nothing was pressed")
        if hits[0].get("enabled") is False:
            raise ValueError(f"{what[1]!r} is disabled, so nothing was pressed")
        f = hits[0]["frame"]
        at = round(f["x"] + f["w"] / 2), round(f["y"] + f["h"] / 2)
        if not tk.on_top(hwnd, at):
            raise ValueError(f"another window lies over {what[1]!r}, so nothing was pressed. That window has to be moved or closed first")
        return hits[0], at

    def taken(hand, before):
        """Until the window has dealt with the press. WPF asks where the mouse is when it hears that the button came up: taken away by then, it was no click."""
        plain, end = (lambda rows: [(of(r), r.get("value"), r.get("enabled")) for r in rows]), time.perf_counter() + .3
        hand.pause(.04)
        while time.perf_counter() < end:
            try:
                if plain(look()) != plain(before):
                    return
            except Exception:                   # it has closed, so it heard
                return
            hand.pause(.01)

    def do(hand, focus):
        def rests():
            if focus.turn and focus.turn.pressed():
                raise ValueError(leases.PRESSED)
        mouse, ours = hand.where(), None
        try:
            rows, wrote = look(), False
            for role, name, text in boxes:
                row, at = one(rows, (role, name))
                if physical.tidy(str(row.get("value") or "")) == physical.tidy(text):
                    continue
                rests()
                hand.click(*at)
                ours, state["wrote"], wrote = at, True, True
                hand.chord([17, 65])
                hand.text(text, **(dict(method="keys") if "\n" not in text else {}))
            if wrote:
                rows = look()
                for role, name, text in boxes:
                    if physical.tidy(str(one(rows, (role, name))[0].get("value") or "")) != physical.tidy(text):
                        raise ValueError(f"{name!r} does not have the text that was meant for it, so nothing was pressed")
            if not button:
                return
            at = one(rows, of(button))[1]
            hand.move(*at)
            ours = at
            rests()                             # the last look. From the next line on it is pressed
            try:
                hand.button("left", True)
            finally:
                state["sent"] = bool(hand.held)
            state["sent"] = True
            try:
                hand.pause(.03)
            finally:
                hand.button("left", False)
            taken(hand, rows)
        finally:
            state["broke"] = bool(focus.turn and focus.turn.pressed())
            if ours and hand.where() == ours:   # else he has moved it himself
                u.SetCursorPos(*mouse)

    me.nothing_sent = True                      # also for who hears of it by an exception
    try:
        for n in range(TRIES):
            r = front(me, window, "whole", dict(do=do))
            if r["ok"] or state["sent"] or not state["broke"]:
                break
            me.check()
    finally:
        me.nothing_sent = not state["sent"]
    return dict(r, ok=r["ok"] or state["sent"], sent=state["sent"], broke=state["broke"],
                text="" if r["ok"] or state["sent"] else r["text"] + (" Part of the text can stand in its box, and no button was pressed" if state["wrote"] else ""))


def unsent(r):
    """Did it send nothing, because this window takes that only while it is in front? Then it can be done there. When the press had begun already ("unverifiable"), it may have arrived, and is never done again."""
    d = r.get("data") or {}
    return not r["ok"] and d.get("effect", "refused") == "refused" and ("Background delivery is not available" in r["text"] or d.get("code") == "background_unavailable")


def deliver(me, window, tool, args):
    """What the driver does with a normal window, and with a deaf one what reaches it."""
    hwnd, what = window.at["window_id"], "mouse" if tool == "click" else "keys"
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
    r = me.hands.call(tool, **args)
    if unsent(r) and not terminal.WINDOW.match(native.kind(hwnd)):         # nothing was sent: this window only takes that while it is in front, as its menus do
        gaming.keys_free()
        return front(me, window, tool, args)
    return r


def outcome(r):
    """What the brain hears of it: that nothing was seen, if so."""
    return dict(r, back=f"that {chords.UNKNOWN}" if r["ok"] and not r["back"] else None)
