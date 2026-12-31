"""Text at the cursor of a code editor that Windows cannot read into, such as Godot's: in one piece, and read back.

Letter by letter some get lost, brackets close themselves and every new line gets the indent twice, and a script that lacks one letter does not run. So it is
pasted, and what stands in front of the cursor then is copied and compared. If that is not the text, it is undone at once and he hears so.
"""
import collections
import contextlib
import re
import time

import activity
import borrow
import deaf
import letgo
import openfile
import pc
import small

PROGRAMS = re.compile(r"(?i)(?:godot.*|robloxstudio.*|zed|sublime_text|devenv|(?:rider|idea|webstorm|clion|goland|rustrover|studio)(?:64)?)\.exe")           # not PyCharm: it moves the indent, and in Python that is the code
SETS_INDENT = re.compile(r"(?i)(?:devenv|(?:rider|idea|webstorm|clion|goland|rustrover|studio)(?:64)?)\.exe")        # these move what is pasted to the depth of its new place
UNDONE = "the editor did not take the text exactly, so I took it out again. The file is as it was"
LEFT = "the editor did not take the text exactly, and I could not make sure that it is out again. Look at the script before anything else"
REDO = re.compile(r"(?i)(?:rider|idea|webstorm|clion|goland|rustrover|studio)(?:64)?\.exe")         # ctrl+y takes a line out there
TYPED = "You typed while I was writing. My text is in, and what you typed is not: type that again."
INEXACT = "You used the window while I was writing, and the editor had not taken my text exactly. Look at that place before you save: Ctrl+Z takes mine back, and what you typed just then may be gone, so type that again."
AT_ONE = "You used the window while I looked where the cursor is. Look at that line: if its line break is gone, Ctrl+Z brings it back."
TYPED_OUT = "You typed while I was writing, and I could not make sure of your script. It is NOT as it was: press Ctrl+Z until it is right, look at it before you save, and type again what is missing of yours."


def code(window, row):
    """Is this the box of the code in VS Code or an editor made from it?"""
    return bool(row) and openfile.fits(window) and window.monaco(row)


def unseen(window):
    """The cursor is in the code, and VS Code tells no other program so."""
    box = openfile.fits(window) and openfile.box(window)
    return box if box and box.get("unseen") and box["focused"] else None


def fits(window):
    return not hasattr(window, "tap") and bool(PROGRAMS.fullmatch(getattr(window, "app", "") or "")) and not deaf.box(window.at["window_id"])


class Seen:
    """What a yes to such a text covers: the program is only a picture, and two pictures of the same script are never read quite alike. The title and nearly all of the words."""

    def __init__(self, window):
        window.look()
        self.title = window.title
        self.words = collections.Counter(w for r in window.rows.values() for w in str(r.get("label") or "").split() if len(w) > 2 and not w.isdigit())

    def __eq__(self, other):
        most = max(self.words.total(), other.words.total())
        return self.title == other.title and (self.words & other.words).total() >= .9 * most

    __hash__ = None


def same(has, text, app):
    """Does what stands in front of the cursor end with exactly this?"""
    if has.endswith(text):
        return True
    if not SETS_INDENT.fullmatch(app):
        return False
    rows, had = ([x.strip() for x in t.split("\n")] for t in (text, has))
    return len(had) >= len(rows) and had[-len(rows):][1:] == rows[1:] and had[-len(rows)].endswith(rows[0])


def put(me, window, text):
    """The driver's own form of answer, or None where the cursor is in no text, and nothing was typed then."""
    text, hwnd = text.replace("\r\n", "\n").replace("\r", "\n"), window.at["window_id"]
    ms, watch = 0, getattr(me, "activity", None)
    inputs = lambda: watch.mark(hwnd)[0] if watch else 0
    stood = ""                                  # what the last look saw in front of the cursor
    began, in_, loose = inputs(), False, False          # in_: our text was pasted. loose: the text in front of the cursor is or was marked, and it is not known yet whether his next letter took its place

    @contextlib.contextmanager
    def to_the_end():
        """What is marked is unmarked again, also after his stop and while he types."""
        halted = getattr(me, "halted", False)
        with letgo.through():
            try:
                me.halted = False
                yield
            finally:
                me.halted = halted or me.halted

    def key(keys, bare=False):
        nonlocal ms
        if not bare:
            me.check()
            me.person_working(window)
        if hasattr(window, "tap"):              # VS Code
            from pilot import Stop              # it imports this
            try:
                return window.chord(keys)
            except Stop as e:
                raise pc.Trouble(str(e))
        r = me.shortcut(keys, window) if "+" in keys else me.send(window, "press_key", **window.at, key=keys)
        ms += r.get("ms") or 0
        if not r["ok"]:
            raise pc.Trouble(r.get("text") or "the editor did not take the key")
    with borrow.Clip(window) as clip:
        def copy(bare=False):
            got = clip.copied(lambda: key("ctrl+c", bare), wait=.6)
            return None if got is None else got.replace("\r\n", "\n")

        def look(first="ctrl+shift+home", bare=False, back="right"):
            """(all that stands in front of the cursor, did he leave the window alone meanwhile). The cursor is where it was afterwards."""
            nonlocal loose
            seen = inputs()
            if not bare:
                me.check()
                me.person_working(window)
            with to_the_end():
                loose = True
                try:
                    key(first, True)
                    got = copy(True)
                finally:
                    key(back, True)
            return got, inputs() == seen

        def before():
            nonlocal loose, stood
            got, clean = look()
            if not clean:
                me.person_working(window)       # it waits until he is done, and raises
            loose, stood = False, got or ""
            return got

        def mend():
            """He used the window, or an error came, while it was marked or before anybody had looked at our text. "in": that stands there, and nothing is gone. "again": it does once more, after what
            he typed in its place was taken back. "other": nothing is gone, and ours is not there exactly. Nothing: it cannot be told. Only what he typed just now is ever taken back, never an older change of his."""
            nonlocal loose
            undone, end = 0, time.monotonic() + 60
            with to_the_end():
                while time.monotonic() < end:
                    if watch and time.perf_counter() - watch.mark(hwnd)[1] < activity.QUIET:
                        letgo.pause(.03)
                        continue
                    typed = inputs() - began
                    marked = copy(True) if undone else None
                    has, clean = look(bare=True)
                    rest, still = look("ctrl+shift+end", True, "left")
                    if not clean or not still:
                        continue
                    has, rest = has or "", rest or ""
                    ours = same(has, text, window.app) or text in has + rest
                    # Taking back marks again what his letter replaced: all that was in front of the cursor. With nothing marked, copying takes the line, and that proves nothing.
                    if not undone and len(has) > 3 * typed and (ours if in_ else has.split("\n")[0] == stood.split("\n")[0]) or undone and marked == has and "\n" in has.strip("\n"):
                        loose = False
                        return "other" if not in_ or not ours else "again" if undone else "in"
                    if undone >= typed:         # a step back for each of his keys at most
                        break
                    key("ctrl+z", True)
                    undone += 1
                for _ in range(undone):
                    key("ctrl+shift+z" if REDO.fullmatch(window.app) else "ctrl+y", True)
            return None

        def put_in():
            nonlocal in_
            clip.put(text)
            key("ctrl+v")
            in_ = True
            return before()

        def take_out():
            nonlocal in_, loose
            key("ctrl+z")
            in_, loose = False, True            # it can have taken back a letter of his instead
            return before()

        def checked(work):
            try:
                return work()
            except BaseException as e:
                if not (loose or in_ and inputs() != began):
                    raise
                how = mend()
                if isinstance(e, letgo.Halt) or getattr(me, "halted", False) or not isinstance(e, Exception):
                    raise
                if how == "in":
                    return text                 # it stands there, and his letters with it
                raise small.Which({"again": TYPED, "other": INEXACT}.get(how, TYPED_OUT)) from e
        try:
            if hasattr(window, "tap") and (marked := copy()) and marked.count("\n") > 4 * text.count("\n") + 4 and (file := openfile.of(window)) and marked.strip() == file.text.strip():
                return dict(ok=False, ms=round(ms, 1), text="all of the file is marked, and this text would have taken its place, so nothing was typed. Press left, and mark only what goes")
            if copy() is None:                  # a marked text or a line comes with this. An empty line, only with the next one, and that marks no more than its line break
                got, clean = look("shift+left")
                if not clean:
                    raise small.Which(AT_ONE)
                if got is None:
                    return None
            loose = False
        except pc.Trouble:
            return None
        try:
            has = checked(put_in)
            if has is not None and same(has, text, window.app):
                return dict(ok=True, ms=round(ms, 1), text="")
            now = checked(take_out)
        except pc.Trouble as e:
            return dict(ok=False, ms=round(ms, 1), text=f"{e}. {LEFT}")
        out = now is not None and has is not None and now != has and (has.startswith(now) or not now)
        return dict(ok=False, ms=round(ms, 1), text=UNDONE if out else LEFT)
