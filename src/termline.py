"""A command in the terminal inside VS Code: typed, read back, and run only when it stands there letter for letter.

VS Code paints its terminal and tells no other program what stands in it. The console behind it does: which line the cursor is on, in a few milliseconds.
pilot.py comes here for the card, for typing and for Enter. What needs a yes is decided there as before.
"""
import json
import re
import subprocess
import sys
import threading
import time
from types import SimpleNamespace

import terminal
from terminal import EDITORS

READY = 40              # seconds that a new terminal may need until its prompt stands there. A busy PC takes fifteen
TAKEN = 4               # and Enter until it is seen
BETWEEN = 60            # and a command until the next line of the same text can follow it
YOUNG = 6               # a shell of that age belongs to the terminal that was opened just now
WIDE = re.compile(r"[\s?\u1100-\U0010ffff]")           # letters that a console tells as two, or as a question mark
PROMPTED = re.compile(r"[>$#%\u276f\u279c\u03bb\u00bb:?] ?$")
OPENS = re.compile(r"(?i)ctrl\+shift\+[`\u00b4\u00f6']|new terminal|split terminal")
TOGGLES = re.compile(r"(?i)^ctrl\+(?:[`\u00b4\u00f6'j]|oem_3|backquote)$|toggle (?:panel|terminal)|\(ctrl\+[j`]\)")       # these can close it as well
ARRIVES, SHOWN, STAYS = 10, 3, .25          # seconds that the cursor may need until it is in a terminal that was opened, or shown, by the step before; and that it has to stay there
SERVES = "import io,json,sys\ncode=compile(json.loads(sys.stdin.readline()),'helper','exec')\nfor line in sys.stdin:\n    sys.stdin=io.StringIO(line)\n    exec(code,{})\n    sys.stdout.flush()\n"


class Reader:
    """terminal.py's small helper, kept running: a new one for each look takes 55 ms. It ends with this program."""

    def __init__(self):
        self.lock, self.p = threading.Lock(), None

    def ask(self, **what):
        with self.lock:
            for _ in range(2):
                try:
                    if self.p is None or self.p.poll() is not None:
                        self.p = subprocess.Popen([sys.executable, "-I", "-S", "-c", SERVES], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=0x08000000)
                        self.p.stdin.write(json.dumps(terminal.HELPER).encode() + b"\n")
                    self.p.stdin.write(json.dumps(what).encode() + b"\n")
                    (late := threading.Timer(10, self.p.kill)).start()         # a console that hangs
                    try:
                        self.p.stdin.flush()
                        return json.loads(self.p.stdout.readline())["found"]
                    finally:
                        late.cancel()
                except (OSError, ValueError):
                    self.p = None
        return []


reader = Reader()


def here(window):
    """Is the cursor in the terminal of VS Code or an editor made from it?"""
    import frontterm                            # here, because the program starts without it
    row = (getattr(window, "app", "") or "").casefold() in EDITORS and hasattr(window, "tap") and frontterm.editor(window)
    return bool(row) and not window.monaco(row)         # a file can be called terminal.py


def arrives(me, window, looked):
    """After a step that brings up a terminal the cursor is in the file for a moment yet. Whether he has to be asked is decided by where the cursor is, so this comes first. looked: has the brain seen the window
    since that step? Says why nothing may be typed, or nothing."""
    last = (getattr(me, "steps", None) or [{}])[-1]
    name = " ".join(str(x) for x in (last.get("keys"), *(last.get("path") or ()), me.pressed.name if last.get("do") == "click" and me.pressed and me.pressed.step.get("id") == last.get("id") else "") if x)
    opened = OPENS.search(name)
    if not opened and not TOGGLES.search(name) or (getattr(window, "app", "") or "").casefold() not in EDITORS or (opened or looked) and here(window.read()):
        return ""
    end, came = time.monotonic() + (ARRIVES if opened else SHOWN), None
    while time.monotonic() < end:
        me.check()
        if not here(window.read()):
            came = None
        elif opened or came and time.monotonic() - came > STAYS:
            return ""
        else:                                   # the same key closes it, and the cursor leaves a moment later too
            came = came or time.monotonic()
        time.sleep(.05)
    return "" if looked and not opened else "nothing was typed, because the cursor has not come into the terminal. Look again, and click into the terminal or the file first"


def shells(window):
    """The shells of its terminals, the oldest first. None of them when they run on another computer."""
    import frontterm
    if frontterm.lent("build", "project").REMOTE.search(window.title or ""):
        return []
    import psutil
    try:
        owner = psutil.Process(terminal.owner(window.at["window_id"]))
        while (parent := owner.parent()) and parent.name().casefold() == owner.name().casefold():
            owner = parent
        return sorted((p for p in owner.children(recursive=True) if terminal.plain(p.name()) in frontterm.SHELLS | terminal.SHELLS), key=lambda p: p.create_time())
    except (psutil.Error, OSError):
        return []


def look(window, among=None):
    """What stands in each of them: {process: terminal.Shown}."""
    pids = [p.pid for p in (shells(window) if among is None else among)]
    return {f["pid"]: terminal.Shown(*f["cursor"]) for f in reader.ask(pids=pids, cursor=True) if f.get("cursor")} if pids else {}


def view(window):
    """This window with the line of its terminal, for the card: he sees what Enter would run. Nothing when there are several terminals, or it cannot be read."""
    if here(window) and len(now := look(window)) == 1:
        return SimpleNamespace(at=window.at, app=window.app, title=window.title, rows={}, term=next(iter(now.values())))


def sign(window):
    """What a yes is about: the lines he would type on. Nothing where they cannot be read, and then it is the picture."""
    return here(window) and {pid: x.sign() for pid, x in look(window).items()} or None


def stands(was, now, typed):
    """Is this typed behind what stood there, and nothing else? A long line goes on in the rows below. The blanks at the end of a row do not show, but all of its rows are equally long."""
    rows, blanks = [*now.lines[:now.at], now.before], lambda x: len(x) - len(x.lstrip(" "))
    for first in range(len(rows) - 1, -1, -1):
        rest, wide = was + typed, set()
        for row, below in zip(rows[first:], rows[first + 1:]):
            if not row or not rest.startswith(row):
                break
            rest = rest[len(row):]
            hidden = blanks(rest) - blanks(below)
            if hidden < 0:
                break
            rest = rest[hidden:]
            wide.add(len(row) + hidden)
        else:
            if rest == rows[-1] and (len(wide) < 2 or not (was + typed).isascii()):        # Chinese letters are twice as wide
                return True
    bare = WIDE.sub("", was + typed)
    return typed > "" and max(typed) > "\u10ff" and bool(WIDE.sub("", typed)) and WIDE.sub("", "".join(rows)).endswith(bare)


def idle(shell):
    import psutil
    try:
        return all(terminal.plain(p.name()) == "conhost" for p in shell.children())
    except psutil.Error:
        return False


def ready(me, window):
    """The terminals, as soon as the one that was opened just now has its prompt. What is typed sooner goes into the one from before, or gets lost. None: it does not come."""
    last = (getattr(me, "steps", None) or [{}])[-1]
    opened = OPENS.search(" ".join(str(last.get(k) or "") for k in ("keys", "path", "value", "text", "called")))
    begun = time.monotonic()
    while True:
        me.check()
        all_ = shells(window)
        now = look(window, all_)
        new = [p for p in all_ if time.time() - p.create_time() < YOUNG + time.monotonic() - begun]
        if opened and not new and time.monotonic() - begun < 2:
            pass
        elif not any(p.pid in now and now[p.pid].works() and idle(p) for p in new):
            return now
        elif time.monotonic() - begun > READY:
            return now if any(terminal.PROMPT.match(x.before) for x in now.values()) else None
        time.sleep(.05)


def begun(shown, mine):
    """What stands behind the prompt already, unless it was typed from here: with that in front, another command would run."""
    prompt = terminal.PROMPT.match(shown.before)
    return "" if not prompt or mine and stands(mine[2], shown, mine[3]) else shown.before[prompt.end():].strip()


def one(me, window, line):
    """One line, typed and looked at. Says what is wrong with it, or nothing."""
    was, mine, me.line = ready(me, window), me.line, None
    if was is None:
        return "nothing was typed, because the new terminal does not show its prompt yet. Wait for it, then type it"
    if len(was) == 1 and (there := begun(*was.values(), mine)):
        return f'nothing was typed, because "{terminal.clean(there)[-200:]}" stands on that line already. Press ctrl+c for an empty line, then type it'
    window.write(line, False)
    if not was:
        return ""                               # another computer, or a program that has the screen for itself: nobody can tell, and the card for Enter says so
    end, last, still, flat = time.monotonic() + 4, None, 0, line.replace("\t", " ")
    while True:
        me.check()
        now = look(window)
        for pid, x in now.items():
            had = was[pid].before if pid in was else ""
            if pid in was and begun(was[pid], mine):
                continue
            if not had.strip() and x.before.endswith(flat) and PROMPTED.search(asks := x.before[:len(x.before) - len(flat)]):       # its prompt came while this was typed
                had = asks
            if stands(had, x, flat):
                me.line = window.at["window_id"], pid, had, flat, set(now)
                return ""
        rows = {pid: (x.at, x.lines) for pid, x in now.items()}
        if rows != last:
            last, still = rows, time.monotonic()
        moved = [x for pid, x in now.items() if pid not in was or (x.at, x.lines) != (was[pid].at, was[pid].lines)]
        if moved and time.monotonic() - still > .6 or time.monotonic() > end:
            break
        time.sleep(.01)
    said = terminal.clean(moved[0].before.strip()[-200:]) if moved else ""
    if not said and any(not terminal.PROMPT.match(x.before) for x in now.values()):       # a program that asks for something and does not show what is typed
        me.told.append("The terminal does not show what was typed, so I cannot say whether it arrived whole.")
        return ""
    return f'the terminal shows "{said}" and not what I typed, so nothing was run. Press ctrl+c for an empty line, then type it again' if said else \
        "nothing was run: the terminal does not show what I typed. Look at it before typing it again"


def enter(me, window):
    """Enter, for the very line that was typed and seen, and whether that line has run. A list of suggestions that is open there takes Enter for itself, and nothing says so. Says what is wrong, or nothing."""
    line, me.line = getattr(me, "line", None), None
    if line and line[0] == window.at["window_id"]:
        now = look(window)
        _, pid, had, typed, all_ = line
        if pid not in now or not stands(had, now[pid], typed):          # what a shell proposes behind the cursor is no part of it
            return "the line in the terminal is not the one that I typed any more, so nothing was run. Look at it first"
        if set(now) - all_:
            return "another terminal has opened since that line was typed, so nothing was run. Look which one has the cursor"
    window.key("enter")
    if line and line[0] == window.at["window_id"]:
        above, end = lambda x: (x.at, x.lines[:x.at]), time.monotonic() + TAKEN
        while (x := look(window).get(pid)) and above(x) == above(now[pid]):
            me.check()
            if time.monotonic() > end:
                return f'enter was pressed, and "{terminal.clean(x.before.strip())[-200:]}" still stands there and has not run. Suggestions can have taken that enter. Look, and press enter again if it is still there'
            time.sleep(.01)
    return ""


def free(shown, prompt):
    """Does it wait for the next command, or line of code? A program with a question of its own would take the next line, or an empty one, for the answer: "yes" to "are you sure"."""
    found = terminal.PROMPT.match(shown.before)
    return bool(found) and not shown.before[found.end():].strip() or shown.before.strip() in (">>>", "...", ">>", prompt.strip())


def put(me, window, text):
    """All of a text: each line is run once it is seen, and the next one is typed when the terminal asks again. The driver's own form of answer."""
    begun, rows = time.perf_counter(), re.split(r"\r\n|\r|\n", text)

    def answer(why=""):
        return dict(ok=not why, ms=round(1000 * (time.perf_counter() - begun), 1), text=why, proved=True)
    pid, prompt = None, ""                      # of the last line that was typed; an empty one after it is for the same terminal
    for n, row in enumerate(rows):
        if row and (why := one(me, window, row)):
            return answer(f"{n} of {len(rows)} lines ran. In the next one {why}" if n else why)
        if n == len(rows) - 1:
            return answer()
        if row and not me.line:
            return answer(f"{row[:80]!r} was typed and not run, because I cannot read what stands on that line. Look at it, then press enter")
        if me.line:
            pid, prompt = me.line[1], me.line[2]
        had = look(window).get(pid)
        if why := enter(me, window):
            return answer(why)
        if not pid or rows[n + 1:] == [""]:     # nothing is left to press or to type
            continue
        end = time.monotonic() + BETWEEN
        while (now := look(window).get(pid)) is None or now.works() or had and (now.at, now.lines) == (had.at, had.lines):
            me.check()
            if time.monotonic() > end:
                return answer(f"{row[:80]!r} is still running, so what stands after it was not typed")
            time.sleep(.05)
        if not free(now, prompt):
            return answer(f'after {row[:80]!r} the terminal asks "{terminal.clean(now.before.strip())[-200:]}", so what stands after it was not typed and no enter was pressed. That answer is his to give')
